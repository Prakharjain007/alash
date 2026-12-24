"use client";

import { useSyncExternalStore } from "react";

import type { Picked } from "@/features/media/uploads/sources";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

import { isTransient } from "@/features/media/retry";
import { askDrive, DriveHttpError, putDriveChunk } from "@/features/media/uploads/drive-upload";
import { webCopies } from "@/features/media/uploads/file-work";
import { linePace } from "@/features/media/uploads/pace";

import { WebCopyError } from "./web-copies";

/**
 * Uploads for share links. Each photo: make the web copies here → ask for upload slots → send the
 * original straight to the studio's Google Drive, with the two web copies alongside → confirm. How many
 * originals go at once is the tab's `linePace`, shared with booking uploads. Any other file
 * (RAW, PSD, video, PDF, ZIP) skips the web copies: it goes to Drive only and the link offers it as a
 * download. Nothing original passes through Studio Slate's storage. Kept for the tab's life.
 */

export type ShareUpload = {
  id: string;
  shareId: string;
  name: string;
  size: number;
  loaded: number;
  state: "queued" | "preparing" | "uploading" | "done" | "failed";
  error?: string;
  picked: Picked;
};

const READY_AHEAD = 3; // files past the line's limit being prepared, so a free place fills at once
const TYPES: Record<string, string> = {
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
  webp: "image/webp",
};

let items: ShareUpload[] = [];
let running = 0;
const listeners = new Set<() => void>();

function emit() {
  for (const listener of listeners) listener();
  guardUnload();
}

function patch(id: string, change: Partial<ShareUpload>) {
  items = items.map((item) => (item.id === id ? { ...item, ...change } : item));
  emit();
}

const active = (u: ShareUpload) => u.state !== "done" && u.state !== "failed";

function leaving(e: BeforeUnloadEvent) {
  e.preventDefault();
}
let guarded = false;
function guardUnload() {
  const busy = items.some(active);
  if (busy !== guarded && typeof window !== "undefined") {
    guarded = busy;
    if (busy) window.addEventListener("beforeunload", leaving);
    else window.removeEventListener("beforeunload", leaving);
  }
}

/** A web-viewable photo type (gets web copies), or null for a file that goes to Drive only. */
export function photoType(file: File): string | null {
  if (Object.values(TYPES).includes(file.type)) return file.type;
  return TYPES[file.name.split(".").pop()?.toLowerCase() ?? ""] ?? null;
}

const SAFE_TYPE = /^[\w.+-]+\/[\w.+-]+$/;

const CHUNK = 64 * 1024 * 1024; // a multiple of Google's 256 KiB
const TRIES = 6;

/**
 * Sends the original to Google's resumable session in chunks; after a dropped connection Google is
 * asked how much it has and the rest follows. Returns the Drive file id.
 */
async function sendToDrive(url: string, file: File, onProgress: (loaded: number) => void): Promise<string> {
  let sent = 0;
  let unsure = false;
  for (let failures = 0; ;) {
    await linePace.take(sent === 0);
    let seen = 0;
    try {
      if (unsure) {
        const where = await askDrive(url, file.size);
        if (where.done) return where.fileId;
        if (where.received > sent) failures = 0; // a weak line that does move bytes never runs out of tries
        sent = where.received;
        unsure = false;
      }
      const reply = await putDriveChunk(url, file, sent, CHUNK, (loaded) => {
        linePace.moved(loaded - seen);
        seen = loaded;
        onProgress(sent + loaded);
      });
      if (reply.done) return reply.fileId;
      sent = reply.received;
      onProgress(sent);
      failures = 0;
      continue;
    } catch (e) {
      if (e instanceof DriveHttpError) {
        if (e.status === 0 || e.status === 429) linePace.trouble();
        if (e.driveFull || e.dailyLimit)
          throw new WebCopyError(
            "Google Drive didn't take this file: it may be full or busy. Try again later.",
          );
      }
      if (!isTransient(e) || ++failures >= TRIES)
        throw new WebCopyError("Sending to Google Drive failed. Try again.");
      unsure = true;
    } finally {
      linePace.give();
    }
    if (!navigator.onLine) {
      failures = 0; // the network's fault, not the file's: wait for it, however long
      await new Promise((r) => window.addEventListener("online", r, { once: true }));
    } else await new Promise((r) => setTimeout(r, 1000 * 2 ** failures)); // another file can use the line
  }
}

async function put(target: { url: string; headers: Record<string, string> }, body: Blob) {
  const response = await fetch(target.url, { method: "PUT", headers: target.headers, body });
  if (!response.ok) throw new WebCopyError("Uploading the web copy failed. Try again.");
}

async function run(item: ShareUpload) {
  const file = item.picked.file;
  let photoId: string | null = null;
  try {
    const photo = photoType(file);
    const type = photo ?? (SAFE_TYPE.test(file.type) ? file.type : "application/octet-stream");
    patch(item.id, { state: "preparing" });
    const copies = photo ? await webCopies(file) : null;
    const slots = await call(
      api.POST("/api/v1/shares/{share_id}/uploads", {
        params: { path: { share_id: item.shareId } },
        body: { files: [{ filename: file.name, size_bytes: file.size, content_type: type }] },
      }),
    );
    if (slots.already_there.length) return patch(item.id, { state: "done", loaded: item.size });
    const ticket = slots.tickets[0];
    if (!ticket) throw new WebCopyError(slots.rejected[0] ?? "This file can't be shared.");
    photoId = ticket.photo_id;
    patch(item.id, { state: "uploading" });
    const stored =
      copies && ticket.thumb && ticket.display
        ? Promise.all([put(ticket.thumb, copies.thumb), put(ticket.display, copies.display)])
        : Promise.resolve();
    stored.catch(() => undefined); // looked at below, once the original is sent
    const driveFileId = await sendToDrive(ticket.drive_upload_url, file, (loaded) =>
      patch(item.id, { loaded }),
    );
    await stored;
    await call(
      api.POST("/api/v1/shares/{share_id}/photos/{photo_id}/complete", {
        params: { path: { share_id: item.shareId, photo_id: ticket.photo_id } },
        body: copies
          ? { drive_file_id: driveFileId, width: copies.width, height: copies.height }
          : { drive_file_id: driveFileId },
      }),
    );
    patch(item.id, { state: "done", loaded: item.size });
  } catch (e) {
    const error =
      e instanceof WebCopyError || e instanceof ApiError ? e.message : "This file didn't upload. Try again.";
    patch(item.id, { state: "failed", error });
    if (photoId) {
      // Best effort: don't leave a half-made photo on the share.
      void api.DELETE("/api/v1/shares/{share_id}/photos/{photo_id}", {
        params: { path: { share_id: item.shareId, photo_id: photoId } },
      });
    }
  }
}

function pump() {
  while (running < linePace.limit + READY_AHEAD) {
    const next = items.find((u) => u.state === "queued");
    if (!next) return;
    running++;
    patch(next.id, { state: "preparing" });
    void run(next).finally(() => {
      running--;
      pump();
    });
  }
}

linePace.onChange(pump);

export const shareUploads = {
  /** Queues photos and files for a share; returns how many were queued. */
  add(shareId: string, picked: Picked[]): number {
    const fresh = picked.map<ShareUpload>((p) => ({
      id: crypto.randomUUID(),
      shareId,
      name: p.file.name,
      size: p.file.size,
      loaded: 0,
      state: "queued",
      picked: p,
    }));
    items = [...items.filter((u) => u.shareId !== shareId || active(u)), ...fresh];
    emit();
    pump();
    return fresh.length;
  },
  retry(shareId: string) {
    items = items.map((u) =>
      u.shareId === shareId && u.state === "failed"
        ? { ...u, state: "queued", loaded: 0, error: undefined }
        : u,
    );
    emit();
    pump();
  },
  dismiss(shareId: string) {
    items = items.filter((u) => u.shareId !== shareId || active(u));
    emit();
  },
};

const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};
const EMPTY: ShareUpload[] = [];

/** Every upload for one share this session (finished ones too, until dismissed or re-added). */
export function useShareUploads(shareId: string): ShareUpload[] {
  const all = useSyncExternalStore(
    subscribe,
    () => items,
    () => EMPTY,
  );
  return all.filter((u) => u.shareId === shareId);
}
