"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

export const shareKeys = {
  all: ["shares"] as const,
  list: (orderId?: string) => ["shares", "list", orderId ?? "all"] as const,
  one: (id: string) => ["shares", "one", id] as const,
};

/** The studio's shares, or those made from one booking. */
export function useShares(orderId?: string, enabled = true) {
  return useQuery({
    queryKey: shareKeys.list(orderId),
    enabled,
    queryFn: () =>
      call(api.GET("/api/v1/shares", { params: { query: orderId ? { order_id: orderId } : {} } })),
  });
}

/** One share with its photos; polls while photos are still being prepared. */
/** `uploading`: photos for this share are still in the upload queue, so keep checking for them. */
export function useShare(id: string, uploading = false) {
  return useQuery({
    queryKey: shareKeys.one(id),
    queryFn: () => call(api.GET("/api/v1/shares/{share_id}", { params: { path: { share_id: id } } })),
    refetchInterval: (q) => {
      const d = q.state.data;
      return uploading || (d && d.photo_count > d.ready_count) ? 4000 : false;
    },
  });
}

function useInvalidate() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: shareKeys.all });
}

export function useCreateShare() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (body: {
      title: string;
      order_id?: string | null;
      expires_on: string;
      pin?: string | null;
      message?: string | null;
    }) => call(api.POST("/api/v1/shares", { body })),
    onSuccess: invalidate,
  });
}

export function useUpdateShare(id: string) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (body: {
      title?: string;
      expires_on?: string;
      pin?: string;
      remove_pin?: boolean;
      message?: string;
    }) =>
      call(
        api.PATCH("/api/v1/shares/{share_id}", {
          params: { path: { share_id: id } },
          body: { remove_pin: false, ...body },
        }),
      ),
    onSuccess: invalidate,
  });
}

export function useDeleteShare() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) =>
      call(api.DELETE("/api/v1/shares/{share_id}", { params: { path: { share_id: id } } })),
    onSuccess: invalidate,
  });
}

export function useRemoveSharePhoto(shareId: string) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (photoId: string) =>
      call(
        api.DELETE("/api/v1/shares/{share_id}/photos/{photo_id}", {
          params: { path: { share_id: shareId, photo_id: photoId } },
        }),
      ),
    onSuccess: invalidate,
  });
}
