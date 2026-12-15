/**
 * The studio's upload queue. One per tab, at app level (not inside the photos panel), so uploads
 * carry on while the studio moves around the app or the tab sits in the background.
 *
 * Every original goes straight from this browser to the studio's Google Drive, in a resumable
 * session our API opens (see the API's DriveUploadTicket); our servers never carry the bytes:
 * - the file goes in 16 MB chunks; a dropped connection loses at most the chunk in flight, the
 *   queue waits for the network (without using up retries), asks Google how much it has and
 *   carries on from there;
 * - after a reload, a crash or a shutdown, the session URL is in IndexedDB, so only the rest is
 *   sent; finished files are never uploaded again;
 * - when Google stops taking a file (the Drive filled up, the session expired, the file arrived
 *   damaged), the API opens a fresh session, on the next Drive if this one is full, and the file
 *   is sent again from the start;
 * - the 2048 px and 400 px web copies are made here too and put to signed storage URLs; when that
 *   isn't possible (RAW, HEIC, an old browser) the server makes them from the original in Drive;
 * - the files themselves come back from saved handles (Chrome/Edge) or from picking them again.
 * Nothing uploads while the browser is closed: that's the desktop app's job.
 */

import { ApiError } from "@/lib/api/errors";

import { withRetry, type RetryOptions } from "../retry";
import { DriveHttpError, type DriveReply } from "./drive-upload";
import type { SavedUpload, UploadPersistence } from "./persist";
import { fingerprint, reopen, type Picked, type Source } from "./sources";

export type UploadState = "queued" | "uploading" | "offline" | "needs_file" | "done" | "failed";

/** What the UI shows for one file. */
export type UploadView = {
  id: string;
  folderId: string;
  orderId: string;
  name: string;
  size: number;
  loaded: number;
  state: UploadState;
  error?: string;
  canReopen: boolean;
};

export type SignedPut = { url: string; headers?: Record<string, string> };
export type Ticket = {
  photo_id: string;
  drive_upload_url: string;
  chunk_size: number;
  thumb: SignedPut | null;
  display: SignedPut | null;
};
/** The file is already in this folder (same name and size): nothing to send. */
export const ALREADY_THERE = "already_there";
export type RestartReason = "full" | "gone" | "corrupt" | "busy";
export type Completion = {
  drive_file_id: string;
  md5: string | null;
  width: number | null;
  height: number | null;
  has_copies: boolean;
};
export type Copies = { thumb: Blob; display: Blob; width: number; height: number };

/** The outside world, injected so the queue can be tested without a browser, Google or a server. */
export type UploadDeps = {
  ticket(
    folderId: string,
    file: { name: string; size: number; type: string },
  ): Promise<Ticket | typeof ALREADY_THERE | string>;
  restart(photoId: string, reason: RestartReason): Promise<Ticket>;
  complete(photoId: string, done: Completion): Promise<void>;
  abort(photoId: string): Promise<void>;
  sendChunk(
    url: string,
    file: Blob,
    start: number,
    chunk: number,
    onProgress: (loaded: number) => void,
  ): Promise<DriveReply>;
  askDrive(url: string, size: number): Promise<DriveReply>;
  /** The web copies, or null when this browser can't make them (the server will). */
  makeCopies(file: File): Promise<Copies | null>;
  putCopy(to: SignedPut, body: Blob): Promise<void>;
  /** The file's MD5, or null to skip the check. */
  md5(file: File): Promise<string | null>;
  /** Resolves true if the API answered (any status), false if the network is down. */
  probe(): Promise<boolean>;
  persistence: UploadPersistence;
  retry?: Omit<RetryOptions, "waitForNetwork">;
  probeEveryMs?: number;
};

const CHUNKS_AT_ONCE = 6; // across all files: enough to fill a studio's uplink
// Most wedding JPEGs are one or two chunks, so as many files as chunk slots keeps every slot busy,
// and one file's ticket/complete round trips overlap other files' bytes.
const FILES_AT_ONCE = CHUNKS_AT_ONCE;
// Decoding a 24 MP photo for its web copies takes ~100 MB of memory: two at a time at most.
const COPIES_AT_ONCE = 2;
const MAX_RESTARTS = 3;
const KEEP_FINISHED_MS = 7 * 24 * 3600 * 1000; // so re-picking a folder skips what's done

type Rec = {
  saved: SavedUpload;
  file: File | null;
  state: UploadState;
  inflight: number;
  /** The saved session may be behind Google (a reload, a broken chunk): ask before sending. */
  unsure: boolean;
};

class Slots {
  private free: number;
  private waiting: (() => void)[] = [];
  constructor(n: number) {
    this.free = n;
  }
  async take(): Promise<void> {
    if (this.free > 0) {
      this.free--;
      return;
    }
    await new Promise<void>((r) => this.waiting.push(r));
  }
  give(): void {
    const next = this.waiting.shift();
    if (next) next();
    else this.free++;
  }
}

/** The file went missing (picked again elsewhere) or the server forgot the upload: start afresh. */
class Restart extends Error {}

/** Why Google or the API stopped taking this file, if a fresh session would fix it. */
function restartReason(e: unknown): RestartReason | null {
  if (e instanceof DriveHttpError) {
    if (e.driveFull) return "full";
    if (e.dailyLimit) return "busy";
    if (e.sessionGone) return "gone";
    return null;
  }
  if (e instanceof ApiError) {
    if (e.code === "upload_corrupt") return "corrupt";
    if (e.code === "upload_incomplete") return "gone"; // Google finished, but not with this file
  }
  return null;
}

export class UploadManager {
  private recs = new Map<string, Rec>();
  private listeners = new Set<() => void>();
  private snapshot: UploadView[] = [];
  private online = true;
  private netWaiters: (() => void)[] = [];
  private probing: ReturnType<typeof setInterval> | null = null;
  private slots = new Slots(CHUNKS_AT_ONCE);
  private copySlots = new Slots(COPIES_AT_ONCE);
  private running = 0;
  private owner: string | null = null;
  private emitTimer: ReturnType<typeof setTimeout> | null = null;

  constructor(private readonly deps: UploadDeps) {}

  // --- subscription (React reads it with useSyncExternalStore) -------------------------------

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  getSnapshot = (): UploadView[] => this.snapshot;

  get isOnline(): boolean {
    return this.online;
  }

  /** Something is being sent or waiting to be sent in this tab. */
  get busy(): boolean {
    return [...this.recs.values()].some((r) => ["queued", "uploading", "offline"].includes(r.state));
  }

  private emit(now = false): void {
    const flush = () => {
      this.emitTimer = null;
      this.snapshot = [...this.recs.values()]
        .filter((r) => !(r.state === "done" && r.saved.finished && !r.file)) // restored history stays hidden
        .map((r) => this.view(r));
      this.listeners.forEach((l) => l());
    };
    if (now) {
      if (this.emitTimer) clearTimeout(this.emitTimer);
      flush();
    } else {
      this.emitTimer ??= setTimeout(flush, 200); // progress: a few times a second is plenty
    }
  }

  private view(r: Rec): UploadView {
    const s = r.saved;
    const loaded = s.finished ? s.size : (s.sent ?? 0) + r.inflight;
    return {
      id: s.id,
      folderId: s.folderId,
      orderId: s.orderId,
      name: s.name,
      size: s.size,
      loaded: Math.min(s.size, loaded),
      state: r.state,
      error: s.error,
      canReopen: Boolean(s.source),
    };
  }

  private set(r: Rec, state: UploadState, error?: string): void {
    r.state = state;
    r.saved.error = error;
    this.emit(true);
  }

  private save(r: Rec): Promise<void> {
    r.saved.updatedAt = Date.now();
    return this.deps.persistence.put(r.saved);
  }

  // --- the session: whose uploads these are ---------------------------------------------------

  /** Loads this account's unfinished uploads. Files reopen by themselves where permission stands. */
  async start(owner: string): Promise<void> {
    if (this.owner === owner) return;
    this.owner = owner;
    for (const [id, r] of this.recs) if (r.saved.owner !== owner && !r.file) this.recs.delete(id);
    const saved = await this.deps.persistence.all(owner);
    for (const s of saved) {
      if (this.recs.has(s.id)) continue;
      if (s.finished && Date.now() - s.updatedAt > KEEP_FINISHED_MS) {
        await this.deps.persistence.remove(s.id);
        continue;
      }
      if (!s.finished && s.photoId && !s.sessionUrl) s.photoId = undefined; // an old storage upload
      this.recs.set(s.id, {
        saved: s,
        file: null,
        state: s.finished ? "done" : "needs_file",
        inflight: 0,
        unsure: true,
      });
    }
    this.emit(true);
    await this.reopenAll(false);
  }

  /** Reopens saved files (Chrome/Edge). With `ask` it must run inside a click: the browser asks once. */
  async reopenAll(ask: boolean): Promise<number> {
    let reopened = 0;
    for (const r of this.recs.values()) {
      if (r.state !== "needs_file" || !r.saved.source) continue;
      const file = await reopen(r.saved.source, fingerprint(r.saved), ask);
      if (file) {
        r.file = file;
        this.set(r, "queued");
        reopened++;
      }
    }
    this.pump();
    return reopened;
  }

  // --- adding files -----------------------------------------------------------------------------

  /**
   * Queues picked files for a folder. A file already uploaded there (same name, size and date) is
   * skipped; one waiting for its file after a reload picks up where it stopped.
   */
  add(folderId: string, orderId: string, picked: Picked[]): { queued: number; alreadyDone: number } {
    if (!this.owner) throw new Error("UploadManager.start() first");
    let queued = 0;
    let alreadyDone = 0;
    const existing = new Map<string, Rec>();
    for (const r of this.recs.values()) {
      if (r.saved.folderId === folderId) existing.set(fingerprint(r.saved), r);
    }
    for (const { file, source } of picked) {
      const known = existing.get(fingerprint(file));
      if (known) {
        if (known.state === "done") alreadyDone++;
        else if (known.state === "needs_file" || known.state === "failed") {
          this.attach(known, file, source);
          queued++;
        }
        continue;
      }
      const saved: SavedUpload = {
        id: crypto.randomUUID(),
        owner: this.owner,
        folderId,
        orderId,
        name: file.name,
        size: file.size,
        lastModified: file.lastModified,
        type: file.type || "application/octet-stream",
        finished: false,
        source,
        updatedAt: Date.now(),
      };
      const rec: Rec = { saved, file, state: "queued", inflight: 0, unsure: false };
      this.recs.set(saved.id, rec);
      existing.set(fingerprint(file), rec);
      void this.save(rec);
      queued++;
    }
    this.emit(true);
    this.pump();
    return { queued, alreadyDone };
  }

  /** Files chosen again after a reload (any folder): matched to waiting uploads by fingerprint. */
  supply(picked: Picked[]): number {
    const waiting = new Map<string, Rec>();
    for (const r of this.recs.values()) if (r.state === "needs_file") waiting.set(fingerprint(r.saved), r);
    let matched = 0;
    for (const { file, source } of picked) {
      const r = waiting.get(fingerprint(file));
      if (!r) continue;
      waiting.delete(fingerprint(file));
      this.attach(r, file, source);
      matched++;
    }
    this.pump();
    return matched;
  }

  private attach(r: Rec, file: File, source: Source | null): void {
    r.file = file;
    if (source) r.saved.source = source;
    this.set(r, "queued");
    void this.save(r);
  }

  /** Retry every failed upload in a folder (or all). */
  retryFailed(folderId?: string): void {
    for (const r of this.recs.values()) {
      if (r.state === "failed" && r.file && (!folderId || r.saved.folderId === folderId)) {
        r.unsure = true;
        this.set(r, "queued");
      }
    }
    this.pump();
  }

  /**
   * Discards uploads waiting for their files: forgotten here and on the server (best effort: the
   * server also cleans up after the resume window, and Google drops unused sessions by itself).
   */
  async forgetWaiting(): Promise<void> {
    const gone = [...this.recs.values()].filter((r) => r.state === "needs_file");
    for (const r of gone) this.recs.delete(r.saved.id);
    this.emit(true);
    for (const { saved } of gone) {
      await this.deps.persistence.remove(saved.id);
      if (saved.photoId) await this.deps.abort(saved.photoId).catch(() => undefined);
    }
  }

  /** Clears finished and failed rows from a folder's list (history is kept for duplicate checks). */
  clearFinished(folderId: string): void {
    for (const [id, r] of this.recs) {
      if (r.saved.folderId !== folderId) continue;
      if (r.state === "done") r.file = null; // hidden, still remembered for "already uploaded"
      if (r.state === "failed") {
        this.recs.delete(id);
        void this.deps.persistence.remove(id);
      }
    }
    this.emit(true);
  }

  // --- network ---------------------------------------------------------------------------------

  /** The browser says it's back online (or offline). Called from window events. */
  setOnline(online: boolean): void {
    if (online) void this.checkNetwork();
    else this.goOffline();
  }

  private goOffline(): void {
    if (!this.online) return;
    this.online = false;
    this.emit(true);
    this.probing ??= setInterval(() => void this.checkNetwork(), this.deps.probeEveryMs ?? 10_000);
  }

  private async checkNetwork(): Promise<boolean> {
    const up = await this.deps.probe();
    if (!up) {
      this.goOffline();
      return false;
    }
    if (this.probing) clearInterval(this.probing);
    this.probing = null;
    if (!this.online) {
      this.online = true;
      this.netWaiters.splice(0).forEach((resolve) => resolve());
      this.emit(true);
    }
    return true;
  }

  /** For withRetry: if the network is down, waits until it's back and says so (true). */
  private waitForNetwork(r: Rec): () => Promise<boolean> {
    return async () => {
      if (this.online && (await this.checkNetwork())) return false; // up: a real failure, count it
      this.set(r, "offline");
      await new Promise<void>((resolve) => this.netWaiters.push(resolve));
      this.set(r, "uploading");
      return true;
    };
  }

  private retry<T>(r: Rec, fn: () => Promise<T>): Promise<T> {
    return withRetry(fn, { attempts: 6, ...this.deps.retry, waitForNetwork: this.waitForNetwork(r) });
  }

  // --- the work --------------------------------------------------------------------------------

  private pump(): void {
    for (const r of this.recs.values()) {
      if (this.running >= FILES_AT_ONCE) break;
      if (r.state !== "queued" || !r.file) continue;
      this.running++;
      this.set(r, "uploading");
      void this.run(r).finally(() => {
        this.running--;
        this.pump();
      });
    }
  }

  private async run(r: Rec): Promise<void> {
    for (let fresh = 0; ; fresh++) {
      try {
        await this.upload(r);
        r.saved.finished = true;
        r.inflight = 0;
        this.set(r, "done");
        await this.save(r);
        return;
      } catch (e) {
        const forgotten = e instanceof ApiError && (e.status === 404 || e.code === "upload_expired");
        if ((e instanceof Restart || forgotten) && fresh < 2) {
          // the server no longer has this upload (cleaned up after the resume window): start afresh
          Object.assign(r.saved, { photoId: undefined, sessionUrl: undefined, sent: undefined });
          r.saved.copiesDone = false;
          r.inflight = 0;
          continue;
        }
        if (e instanceof ApiError && e.code === "upload_done") {
          r.saved.finished = true; // a restart after the photo had already arrived
          this.set(r, "done");
          await this.save(r);
          return;
        }
        const message = e instanceof Error ? e.message : "Upload failed";
        this.set(r, "failed", message);
        await this.save(r);
        return;
      }
    }
  }

  private adopt(r: Rec, t: Ticket): void {
    Object.assign(r.saved, {
      photoId: t.photo_id,
      sessionUrl: t.drive_upload_url,
      chunkSize: t.chunk_size,
      sent: 0,
    });
    r.unsure = false;
    r.inflight = 0;
  }

  private async upload(r: Rec): Promise<void> {
    const s = r.saved;
    const file = r.file;
    if (!file) throw new Restart();
    let ticket: Ticket | null = null;
    if (!s.photoId || !s.sessionUrl) {
      const t = await this.retry(r, () => this.deps.ticket(s.folderId, s));
      if (t === ALREADY_THERE) return; // already in this folder: never sent twice
      if (typeof t === "string") throw new Error(t); // refused: wrong type, too large, no Drive…
      ticket = t;
      this.adopt(r, t);
      await this.save(r);
    }
    if (ticket) await this.sendCopies(r, file, ticket);
    if (s.md5 === undefined) {
      s.md5 = (await this.deps.md5(file).catch(() => null)) ?? "";
      await this.save(r);
    }
    for (let restarts = 0; ; restarts++) {
      try {
        const fileId = await this.sendOriginal(r, file);
        await this.retry(r, () =>
          this.deps.complete(s.photoId!, {
            drive_file_id: fileId,
            md5: s.md5 || null,
            width: s.copiesDone ? (s.width ?? null) : null,
            height: s.copiesDone ? (s.height ?? null) : null,
            has_copies: Boolean(s.copiesDone),
          }),
        );
        return;
      } catch (e) {
        const reason = restartReason(e);
        if (!reason || restarts >= MAX_RESTARTS) throw e;
        const t = await this.retry(r, () => this.deps.restart(s.photoId!, reason));
        this.adopt(r, t);
        await this.sendCopies(r, file, t); // fresh signed URLs, if the first copies didn't make it
        await this.save(r);
        this.emit(true);
      }
    }
  }

  /** The web copies, when this browser can make them. A failure here never fails the upload. */
  private async sendCopies(r: Rec, file: File, t: Ticket): Promise<void> {
    const s = r.saved;
    if (s.copiesDone || !t.thumb || !t.display) return;
    await this.copySlots.take();
    try {
      const copies = await this.deps.makeCopies(file);
      if (!copies) return;
      await this.retry(r, () => this.deps.putCopy(t.thumb!, copies.thumb));
      await this.retry(r, () => this.deps.putCopy(t.display!, copies.display));
      Object.assign(s, { copiesDone: true, width: copies.width, height: copies.height });
      await this.save(r);
    } catch {
      // the server makes them from the original in Drive instead
    } finally {
      this.copySlots.give();
    }
  }

  /** Sends the original to Google, chunk by chunk, from wherever Google says it stands. */
  private async sendOriginal(r: Rec, file: File): Promise<string> {
    const s = r.saved;
    const url = s.sessionUrl!;
    const chunk = s.chunkSize!;
    for (;;) {
      const reply = await this.retry(r, async () => {
        if (r.unsure) {
          const where = await this.deps.askDrive(url, s.size);
          r.unsure = false;
          if (where.done) return where;
          s.sent = where.received;
          this.emit(true);
        }
        await this.slots.take();
        try {
          return await this.deps.sendChunk(url, file, s.sent ?? 0, chunk, (loaded) => {
            r.inflight = loaded;
            this.emit();
          });
        } catch (e) {
          r.unsure = true; // part of the chunk may have arrived: ask before the next try
          r.inflight = 0;
          throw e;
        } finally {
          this.slots.give();
        }
      });
      r.inflight = 0;
      if (reply.done) {
        s.sent = s.size;
        await this.save(r);
        return reply.fileId;
      }
      s.sent = reply.received;
      await this.save(r);
      this.emit();
    }
  }
}
