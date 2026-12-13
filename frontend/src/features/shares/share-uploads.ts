"use client";

import { useSyncExternalStore } from "react";

import type { Picked } from "@/features/media/uploads/sources";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

import { makeWebCopies, WebCopyError } from "./web-copies";

/**
 * Uploads for share links. Each photo: make the web copies here → ask for upload slots → send the
 * original straight to the studio's Google Drive → send the two web copies → confirm. Any other file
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

const AT_ONCE = 2;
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

/** PUT the original to Google's upload session, reporting progress; returns the Drive file id. */
function sendToDrive(url: string, file: File, type: string, onProgress: (loaded: number) => void) {
  return new Promise<string>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", url);
    xhr.setRequestHeader("Content-Type", type);
    xhr.upload.onprogress = (e) => onProgress(e.loaded);
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          return resolve(String(JSON.parse(xhr.responseText).id));
        } catch {
          // fall through to the error below
        }
      }
      reject(
        new WebCopyError(
          xhr.status === 403 || xhr.status === 429
            ? "Google Drive didn't take this file: it may be full or busy. Try again later."
            : "Sending to Google Drive failed. Try again.",
        ),
      );
    };
    xhr.onerror = () => reject(new WebCopyError("Lost the connection to Google Drive. Try again."));
    xhr.send(file);
  });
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
    const copies = photo ? await makeWebCopies(file) : null;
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
    const driveFileId = await sendToDrive(ticket.drive_upload_url, file, type, (loaded) =>
      patch(item.id, { loaded }),
    );
    if (copies && ticket.thumb && ticket.display) {
      await put(ticket.thumb, copies.thumb);
      await put(ticket.display, copies.display);
    }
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
  while (running < AT_ONCE) {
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
