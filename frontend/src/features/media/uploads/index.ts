"use client";

import { useEffect, useSyncExternalStore } from "react";

import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

import { putWithProgress } from "../api";
import { UploadManager, type UploadView } from "./manager";
import { IndexedDbPersistence, MemoryPersistence } from "./persist";

const browser = typeof window !== "undefined";

/** The tab's one upload queue. Lives as long as the page, whatever page of the app is showing. */
export const uploads = new UploadManager({
  async ticket(folderId, file) {
    const batch = await call(
      api.POST("/api/v1/media/folders/{folder_id}/uploads", {
        params: { path: { folder_id: folderId } },
        body: { files: [{ filename: file.name, size_bytes: file.size, content_type: file.type }] },
      }),
    );
    return batch.tickets[0] ?? batch.rejected[0] ?? "This file can't be uploaded.";
  },
  resume: (photoId, token) =>
    call(
      api.POST("/api/v1/media/photos/{photo_id}/resume", {
        params: { path: { photo_id: photoId } },
        body: { upload_token: token },
      }),
    ),
  async complete(photoId, token) {
    await call(
      api.POST("/api/v1/media/photos/{photo_id}/complete", {
        params: { path: { photo_id: photoId } },
        body: { upload_token: token },
      }),
    );
  },
  async abort(photoId, token) {
    await call(
      api.POST("/api/v1/media/photos/{photo_id}/abort", {
        params: { path: { photo_id: photoId } },
        body: { upload_token: token },
      }),
    );
  },
  putPart: (url, body, onProgress) => putWithProgress(url, body, {}, (f) => onProgress(f * body.size)),
  async probe() {
    try {
      await fetch("/api/v1/auth/me", { cache: "no-store", credentials: "same-origin" });
      return true; // any answer, even 401, means the network is back
    } catch {
      return false;
    }
  },
  persistence: browser && "indexedDB" in window ? new IndexedDbPersistence() : new MemoryPersistence(),
});

let wired = false;
let wakeLock: { release(): Promise<void> } | null = null;

function syncWakeLock(): void {
  // keeps the screen (and so the computer) awake while uploading; browsers allow it only while visible
  const nav = navigator as Navigator & { wakeLock?: { request(type: "screen"): Promise<typeof wakeLock> } };
  if (uploads.busy && document.visibilityState === "visible" && !wakeLock && nav.wakeLock) {
    nav.wakeLock.request("screen").then(
      (lock) => (wakeLock = lock),
      () => undefined,
    );
  } else if (!uploads.busy && wakeLock) {
    void wakeLock.release().catch(() => undefined);
    wakeLock = null;
  }
}

function wireBrowser(): void {
  if (wired || !browser) return;
  wired = true;
  window.addEventListener("online", () => uploads.setOnline(true));
  window.addEventListener("offline", () => uploads.setOnline(false));
  if (!navigator.onLine) uploads.setOnline(false);
  // closing or reloading mid-upload: the browser asks first (finished parts are kept either way)
  window.addEventListener("beforeunload", (e) => {
    if (!uploads.busy) return;
    e.preventDefault();
    e.returnValue = "";
  });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") wakeLock = null; // released by the browser when hidden
    syncWakeLock();
  });
  uploads.subscribe(syncWakeLock);
}

/** Starts the queue for this account and studio (from the app shell), then reads it. */
export function useUploadQueue(owner: string): UploadView[] {
  useEffect(() => {
    wireBrowser();
    void uploads.start(owner);
  }, [owner]);
  return useUploads();
}

/** The queue's current rows (for the photos panel and the shell banner). */
export function useUploads(): UploadView[] {
  return useSyncExternalStore(uploads.subscribe, uploads.getSnapshot, () => EMPTY);
}

const EMPTY: UploadView[] = [];

export type { UploadView };
