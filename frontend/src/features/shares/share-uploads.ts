"use client";

import { useSyncExternalStore } from "react";

import { drivePlumbing, wireQueue } from "@/features/media/uploads";
import { webCopies } from "@/features/media/uploads/file-work";
import {
  ALREADY_THERE,
  UploadManager,
  type Ticket,
  type UploadDeps,
  type UploadView,
} from "@/features/media/uploads/manager";
import { savedUploads } from "@/features/media/uploads/persist";
import type { Picked } from "@/features/media/uploads/sources";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

/**
 * Uploads for share links, on the same queue as booking photos (`UploadManager`), so they resume after a
 * reload, come back by themselves after failures and never send a file twice. What differs: the API
 * routes, and that any file can be shared. A photo gets its web copies made here (or by the server when
 * this browser can't); RAW, PSD, video, PDF, ZIP go to Drive only and the link offers them as a download.
 * In this queue a "folder" and an "order" are both the share.
 */

export type ShareUpload = UploadView;

const CHUNK = 64 * 1024 * 1024; // a multiple of Google's 256 KiB
const TYPES: Record<string, string> = {
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
  webp: "image/webp",
};

/** A web-viewable photo type (gets web copies), or null for a file that goes to Drive only. */
export function photoType(file: { name: string; type: string }): string | null {
  if (Object.values(TYPES).includes(file.type)) return file.type;
  return TYPES[file.name.split(".").pop()?.toLowerCase() ?? ""] ?? null;
}

const SAFE_TYPE = /^[\w.+-]+\/[\w.+-]+$/;

/** The shares API answers 409 when Google is slow or busy; for the queue that's "try again later". */
async function patiently<T>(work: Promise<T>): Promise<T> {
  try {
    return await work;
  } catch (e) {
    if (e instanceof ApiError && (e.code === "drive_unavailable" || e.code === "drive_busy"))
      throw new ApiError(503, e.code, e.message);
    throw e;
  }
}

type Asked = { name: string; size: number; type: string };

async function tickets(shareId: string, files: Asked[]) {
  const batch = await patiently(
    call(
      api.POST("/api/v1/shares/{share_id}/uploads", {
        params: { path: { share_id: shareId } },
        body: {
          files: files.map((f) => ({
            filename: f.name,
            size_bytes: f.size,
            content_type: photoType(f) ?? (SAFE_TYPE.test(f.type) ? f.type : "application/octet-stream"),
          })),
        },
      }),
    ),
  );
  // tickets come in the order asked, without the files already there or refused ("name: why")
  const left = [...batch.tickets];
  return files.map((f): Ticket | typeof ALREADY_THERE | { refused: string } => {
    if (batch.already_there.includes(f.name)) return ALREADY_THERE;
    const refused = batch.rejected.find((line) => line.startsWith(`${f.name}: `));
    const ticket = refused ? undefined : left.shift();
    return ticket ? { ...ticket, chunk_size: CHUNK } : { refused: refused ?? "This file can't be shared." };
  });
}

const remove = (shareId: string, photoId: string) =>
  call(
    api.DELETE("/api/v1/shares/{share_id}/photos/{photo_id}", {
      params: { path: { share_id: shareId, photo_id: photoId } },
    }),
  );

export const shareDeps: UploadDeps = {
  ...drivePlumbing,
  tickets,
  async restart(photoId, _reason, upload) {
    // a share has no "restart": the half-made item goes and a new one takes its place
    await remove(upload.folderId, photoId).catch((e) => {
      if (!(e instanceof ApiError && e.status === 404)) throw e;
    });
    const [answer] = await tickets(upload.folderId, [upload]);
    if (answer === ALREADY_THERE) throw new ApiError(409, "upload_done", "This file has already arrived.");
    if (!answer || "refused" in answer) throw new Error(answer?.refused ?? "This file can't be shared.");
    return answer;
  },
  async complete(photoId, done, upload) {
    await patiently(
      call(
        api.POST("/api/v1/shares/{share_id}/photos/{photo_id}/complete", {
          params: { path: { share_id: upload.folderId, photo_id: photoId } },
          body: done.has_copies
            ? { drive_file_id: done.drive_file_id, width: done.width, height: done.height }
            : { drive_file_id: done.drive_file_id },
        }),
      ),
    );
  },
  async abort(photoId, upload) {
    await remove(upload.folderId, photoId);
  },
  makeCopies: (file) => (photoType(file) ? webCopies(file) : Promise.resolve(null)),
  md5: async () => null, // the shares API checks the size Google reports; files can be gigabytes
  persistence: savedUploads("studio-slate-share-uploads"),
};

export const shareQueue = new UploadManager(shareDeps);
wireQueue(shareQueue);

export const shareUploads = {
  /** Queues photos and files for a share; returns how many were queued. */
  add(shareId: string, picked: Picked[]): number {
    const { queued, alreadyDone } = shareQueue.add(shareId, shareId, picked);
    return queued + alreadyDone;
  },
  retry: (shareId: string) => shareQueue.retryFailed(shareId),
  dismiss: (shareId: string) => shareQueue.clearFinished(shareId),
};

const EMPTY: ShareUpload[] = [];

/** This share's uploads: those under way or waiting, and the latest finished ones until dismissed. */
export function useShareUploads(shareId: string): ShareUpload[] {
  const all = useSyncExternalStore(shareQueue.subscribe, shareQueue.getSnapshot, () => EMPTY);
  return all.filter((u) => u.folderId === shareId && (u.state !== "done" || u.current));
}
