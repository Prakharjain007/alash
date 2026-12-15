"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";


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
