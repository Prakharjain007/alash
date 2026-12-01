"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

import { UploadHttpError } from "./retry";

export const mediaKeys = {
  drive: ["media", "drive"] as const,
  folders: (orderId: string) => ["media", "folders", orderId] as const,
  summary: (folderId: string) => ["media", "summary", folderId] as const,
};

export function useDriveStatus(enabled = true) {
  return useQuery({
    queryKey: mediaKeys.drive,
    queryFn: () => call(api.GET("/api/v1/media/drive")),
    enabled,
  });
}

export function useFolders(orderId: string) {
  return useQuery({
    queryKey: mediaKeys.folders(orderId),
    queryFn: () =>
      call(api.GET("/api/v1/media/orders/{order_id}/folders", { params: { path: { order_id: orderId } } })),
  });
}

/** A folder's photos as counts (processed, failed, in Drive): the studio sees progress, not images. */
export function useFolderSummary(folderId: string | null) {
  return useQuery({
    queryKey: mediaKeys.summary(folderId ?? "none"),
    queryFn: () =>
      call(
        api.GET("/api/v1/media/folders/{folder_id}/summary", {
          params: { path: { folder_id: folderId! } },
        }),
      ),
    enabled: Boolean(folderId),
    // Keep counting while photos are still being processed or saved to Drive.
    refetchInterval: (q) =>
      q.state.data && (q.state.data.processing > 0 || q.state.data.drive_waiting > 0) ? 3000 : false,
  });
}

/** PUT a file to its signed URL with progress. Resolves on 2xx, rejects with UploadHttpError. */
export function putWithProgress(
  url: string,
  body: Blob,
  headers: Record<string, string>,
  onProgress: (fraction: number) => void,
  stallMs = 60_000,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    // A connection that dies quietly (Wi-Fi switch, sleep) can hang without an error: if nothing
    // moves for a minute, give up on this try so the queue can retry or wait for the network.
    let stall = setTimeout(() => xhr.abort(), stallMs);
    const moved = () => {
      clearTimeout(stall);
      stall = setTimeout(() => xhr.abort(), stallMs);
    };
    xhr.open("PUT", url);
    for (const [k, v] of Object.entries(headers)) xhr.setRequestHeader(k, v);
    xhr.upload.onprogress = (e) => {
      moved();
      if (e.lengthComputable) onProgress(e.loaded / e.total);
    };
    xhr.onload = () => {
      clearTimeout(stall);
      if (xhr.status >= 200 && xhr.status < 300) resolve();
      else reject(new UploadHttpError(xhr.status));
    };
    xhr.onerror = xhr.onabort = () => {
      clearTimeout(stall);
      reject(new UploadHttpError(0));
    };
    xhr.send(body);
  });
}

/** Where a folder's new originals go and how much room is left there (checked before uploading). */
export function useDriveSpace(folderId: string | null, enabled = true) {
  return useQuery({
    queryKey: ["media", "drive-space", folderId ?? "none"],
    enabled: enabled && Boolean(folderId),
    queryFn: () =>
      call(
        api.GET("/api/v1/media/folders/{folder_id}/drive-space", {
          params: { path: { folder_id: folderId! } },
        }),
      ),
  });
}
