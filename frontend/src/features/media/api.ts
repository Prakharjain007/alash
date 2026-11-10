"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

export const mediaKeys = {
  drive: ["media", "drive"] as const,
  folders: (orderId: string) => ["media", "folders", orderId] as const,
  photos: (folderId: string) => ["media", "photos", folderId] as const,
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

export function usePhotos(folderId: string | null) {
  return useQuery({
    queryKey: mediaKeys.photos(folderId ?? "none"),
    queryFn: () =>
      call(
        api.GET("/api/v1/media/folders/{folder_id}/photos", {
          params: { path: { folder_id: folderId! }, query: { limit: 500 } },
        }),
      ),
    enabled: Boolean(folderId),
    // Keep polling while photos are still being processed.
    refetchInterval: (q) => (q.state.data?.items.some((p) => p.status === "processing") ? 3000 : false),
  });
}

/** PUT a file to its signed URL with progress. Resolves on 2xx, rejects otherwise. */
export function putWithProgress(
  url: string,
  file: File,
  headers: Record<string, string>,
  onProgress: (fraction: number) => void,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", url);
    for (const [k, v] of Object.entries(headers)) xhr.setRequestHeader(k, v);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () =>
      xhr.status >= 200 && xhr.status < 300 ? resolve() : reject(new Error(`status ${xhr.status}`));
    xhr.onerror = () => reject(new Error("network"));
    xhr.send(file);
  });
}
