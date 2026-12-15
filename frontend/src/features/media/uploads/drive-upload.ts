/**
 * Sends a file to a Google Drive resumable upload session, straight from the browser. The session
 * URL comes from our API (which opened it for this site's origin) and holds no token; the studio's
 * Google login never reaches the browser.
 *
 * Google's protocol: PUT chunks (multiples of 256 KiB) with `Content-Range: bytes a-b/total`; each
 * answer is 308 with `Range: bytes=0-N` (what Google has) until the last, which is 200/201 with the
 * file. `Content-Range: bytes * /total` (no space) asks where things stand, e.g. after a dropped
 * connection.
 */

import { UploadHttpError } from "../retry";

/** Where a session stands: Google has `received` bytes, or the file is finished. */
export type DriveReply = { done: false; received: number } | { done: true; fileId: string };

/** Google refused a chunk; `reason` is its error reason (e.g. storageQuotaExceeded). */
export class DriveHttpError extends UploadHttpError {
  constructor(
    status: number,
    readonly reason: string,
  ) {
    super(status);
    this.name = "DriveHttpError";
  }

  /** The session is gone (expired after about a week, or cancelled): a new one is needed. */
  get sessionGone(): boolean {
    return this.status === 404 || this.status === 410;
  }

  /** The Drive filled up mid-file: a new session on the next Drive is needed. */
  get driveFull(): boolean {
    return this.reason === "storageQuotaExceeded";
  }

  /** Google's daily upload limit for this account. */
  get dailyLimit(): boolean {
    return this.reason === "uploadLimitExceeded" || this.reason === "dailyLimitExceeded";
  }
}

const RATE_LIMITS = new Set(["rateLimitExceeded", "userRateLimitExceeded"]);

function reasonOf(text: string): string {
  try {
    return String(JSON.parse(text)?.error?.errors?.[0]?.reason ?? "");
  } catch {
    return "";
  }
}

function reply(xhr: XMLHttpRequest): DriveReply {
  if (xhr.status === 200 || xhr.status === 201) {
    const fileId = String(JSON.parse(xhr.responseText || "{}").id ?? "");
    if (!fileId) throw new DriveHttpError(502, "noFileId");
    return { done: true, fileId };
  }
  // 308 "Resume Incomplete": Range says what Google has; none means nothing yet
  const range = /bytes=0-(\d+)/.exec(xhr.getResponseHeader("Range") ?? "");
  return { done: false, received: range ? Number(range[1]) + 1 : 0 };
}

function put(
  url: string,
  body: Blob | null,
  contentRange: string,
  onProgress: (loaded: number) => void,
  stallMs: number,
): Promise<DriveReply> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    // a connection that dies quietly (Wi-Fi switch, sleep) can hang: give up if nothing moves
    let stall = setTimeout(() => xhr.abort(), stallMs);
    const moved = () => {
      clearTimeout(stall);
      stall = setTimeout(() => xhr.abort(), stallMs);
    };
    xhr.open("PUT", url);
    xhr.setRequestHeader("Content-Range", contentRange);
    xhr.upload.onprogress = (e) => {
      moved();
      onProgress(e.loaded);
    };
    xhr.onload = () => {
      clearTimeout(stall);
      if (xhr.status === 200 || xhr.status === 201 || xhr.status === 308) {
        try {
          resolve(reply(xhr));
        } catch (e) {
          reject(e);
        }
      } else {
        const reason = reasonOf(xhr.responseText);
        // a short-term rate limit is a 403 from Google: retry it like a 429
        const status = xhr.status === 403 && RATE_LIMITS.has(reason) ? 429 : xhr.status;
        reject(new DriveHttpError(status, reason));
      }
    };
    xhr.onerror = xhr.onabort = () => {
      clearTimeout(stall);
      reject(new DriveHttpError(0, ""));
    };
    xhr.send(body);
  });
}

/** Sends `file[start, start + chunk)` and says where the session stands afterwards. */
export function putDriveChunk(
  url: string,
  file: Blob,
  start: number,
  chunk: number,
  onProgress: (loaded: number) => void,
  stallMs = 60_000,
): Promise<DriveReply> {
  const end = Math.min(file.size, start + chunk);
  const range = file.size === 0 ? "bytes */0" : `bytes ${start}-${end - 1}/${file.size}`;
  return put(url, file.slice(start, end), range, onProgress, stallMs);
}

/** Asks Google how much of the file it has (after a break, a reload or a timeout). */
export function askDrive(url: string, size: number, stallMs = 30_000): Promise<DriveReply> {
  return put(url, null, `bytes */${size}`, () => undefined, stallMs);
}
