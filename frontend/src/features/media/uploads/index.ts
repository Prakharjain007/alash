"use client";

import { useEffect, useSyncExternalStore } from "react";

import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

import { UploadHttpError } from "../retry";
import { askDrive, putDriveChunk } from "./drive-upload";
import { md5, webCopies } from "./file-work";
import { ALREADY_THERE, UploadManager, type UploadDeps, type UploadView } from "./manager";
import { linePace } from "./pace";
import { savedUploads } from "./persist";

const browser = typeof window !== "undefined";

/** Holds one upload for this tab. The browser lets go by itself when the tab closes or crashes. */
function lock(id: string): Promise<(() => void) | null> {
  if (!browser || !navigator.locks) return Promise.resolve(() => undefined);
  return new Promise((resolve, reject) => {
    navigator.locks
      .request(`studio-slate-upload:${id}`, { ifAvailable: true }, (held) => {
        if (!held) return resolve(null);
        return new Promise<void>((release) => resolve(release));
      })
      .catch(reject);
  });
}

/** What every upload queue in the tab shares: Google, the line, and one tab per upload. */
export const drivePlumbing = {
  sendChunk: (url, file, start, chunk, onProgress) => putDriveChunk(url, file, start, chunk, onProgress),
  askDrive: (url, size) => askDrive(url, size),
  async putCopy(to, body) {
    const res = await fetch(to.url, { method: "PUT", body, headers: to.headers });
    if (!res.ok) throw new UploadHttpError(res.status);
  },
  lock,
  pace: linePace,
  async probe() {
    try {
      await fetch("/api/v1/auth/me", { cache: "no-store", credentials: "same-origin" });
      return true; // any answer, even 401, means the network is back
    } catch {
      return false;
    }
  },
} satisfies Partial<UploadDeps>;

/** The tab's queue for booking photos. Lives as long as the page, whatever page of the app is showing. */
export const uploads = new UploadManager({
  ...drivePlumbing,
  async tickets(folderId, files) {
    const batch = await call(
      api.POST("/api/v1/media/folders/{folder_id}/uploads", {
        params: { path: { folder_id: folderId } },
        body: {
          files: files.map((f) => ({ filename: f.name, size_bytes: f.size, content_type: f.type })),
        },
      }),
    );
    // tickets come in the order asked, without the files already there or refused ("name: why")
    const tickets = [...batch.tickets];
    return files.map((f) => {
      if (batch.already_there.includes(f.name)) return ALREADY_THERE;
      const refused = batch.rejected.find((line) => line.startsWith(`${f.name}: `));
      return refused ? { refused } : (tickets.shift() ?? { refused: "This file can't be uploaded." });
    });
  },
  restart: (photoId, reason) =>
    call(
      api.POST("/api/v1/media/photos/{photo_id}/restart", {
        params: { path: { photo_id: photoId } },
        body: { reason },
      }),
    ),
  async complete(photoId, done) {
    await call(
      api.POST("/api/v1/media/photos/{photo_id}/complete", {
        params: { path: { photo_id: photoId } },
        body: done,
      }),
    );
  },
  async abort(photoId) {
    await call(
      api.POST("/api/v1/media/photos/{photo_id}/abort", { params: { path: { photo_id: photoId } } }),
    );
  },
  // JPEG/PNG/WebP only: RAW and HEIC copies are made on the server from the original in Drive
  makeCopies: (file) =>
    /^image\/(jpeg|png|webp)$/.test(file.type) ? webCopies(file) : Promise.resolve(null),
  md5,
  persistence: savedUploads("studio-slate-uploads"),
});

const queues: UploadManager[] = [];
const busy = () => queues.some((q) => q.busy);

/** Another queue in this tab (share links): it hears about the network, and keeps the tab awake. */
export function wireQueue(queue: UploadManager): void {
  queues.push(queue);
  queue.subscribe(syncWakeLock);
}

let wired = false;
let wakeLock: { release(): Promise<void> } | null = null;

function syncWakeLock(): void {
  // keeps the screen (and so the computer) awake while uploading; browsers allow it only while visible
  const nav = navigator as Navigator & { wakeLock?: { request(type: "screen"): Promise<typeof wakeLock> } };
  if (busy() && document.visibilityState === "visible" && !wakeLock && nav.wakeLock) {
    nav.wakeLock.request("screen").then(
      (lock) => (wakeLock = lock),
      () => undefined,
    );
  } else if (!busy() && wakeLock) {
    void wakeLock.release().catch(() => undefined);
    wakeLock = null;
  }
}

function wireBrowser(): void {
  if (wired || !browser) return;
  wired = true;
  window.addEventListener("online", () => queues.forEach((q) => q.setOnline(true)));
  window.addEventListener("offline", () => queues.forEach((q) => q.setOnline(false)));
  if (!navigator.onLine) queues.forEach((q) => q.setOnline(false));
  // closing or reloading mid-upload: the browser asks first (finished parts are kept either way)
  window.addEventListener("beforeunload", (e) => {
    if (!busy()) return;
    e.preventDefault();
    e.returnValue = "";
  });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") wakeLock = null; // released by the browser when hidden
    syncWakeLock();
  });
}

wireQueue(uploads);

/** Starts a queue for this account and studio (from the app shell), then reads it. */
export function useUploadQueue(queue: UploadManager, owner: string): UploadView[] {
  useEffect(() => {
    wireBrowser();
    void queue.start(owner);
  }, [queue, owner]);
  return useSyncExternalStore(queue.subscribe, queue.getSnapshot, () => EMPTY);
}

/** The queue's current rows (for the photos panel and the shell banner). */
export function useUploads(): UploadView[] {
  return useSyncExternalStore(uploads.subscribe, uploads.getSnapshot, () => EMPTY);
}

const EMPTY: UploadView[] = [];

export type { UploadView };
