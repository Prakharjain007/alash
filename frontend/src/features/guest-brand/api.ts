import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

export type BrandOut = S["GuestBrandOut"];
export type BrandIn = S["GuestBrandIn"];
export type ImageKind = S["BrandUploadIn"]["kind"];

const key = (orderId?: string) => ["guest-brand", orderId ?? "studio"] as const;

export function useGuestBrandOptions() {
  return useQuery({
    queryKey: ["guest-brand", "options"],
    queryFn: () => call(api.GET("/api/v1/guest-brand/options")),
    staleTime: Infinity,
  });
}

/** The studio's look, or an event's (its own, else the studio's: `saved` says which). */
export function useGuestBrand(orderId?: string) {
  return useQuery({
    queryKey: key(orderId),
    queryFn: () =>
      orderId
        ? call(api.GET("/api/v1/guest-brand/orders/{order_id}", { params: { path: { order_id: orderId } } }))
        : call(api.GET("/api/v1/guest-brand")),
  });
}

export function useSaveGuestBrand(orderId?: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: BrandIn) =>
      orderId
        ? call(
            api.PUT("/api/v1/guest-brand/orders/{order_id}", {
              params: { path: { order_id: orderId } },
              body,
            }),
          )
        : call(api.PUT("/api/v1/guest-brand", { body })),
    onSuccess: (out) => {
      qc.setQueryData(key(orderId), out);
      // events without their own look follow the studio's
      if (!orderId)
        void qc.invalidateQueries({
          queryKey: ["guest-brand"],
          predicate: (q) => !["options", "studio"].includes(String(q.queryKey[1])),
        });
    },
  });
}

/** The event goes back to the studio's look. */
export function useResetGuestBrand(orderId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      call(api.DELETE("/api/v1/guest-brand/orders/{order_id}", { params: { path: { order_id: orderId } } })),
    onSuccess: (out) => qc.setQueryData(key(orderId), out),
  });
}

export const IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp"] as const;
export const IMAGE_LIMITS: Record<ImageKind, { bytes: number; label: string }> = {
  cover: { bytes: 10 * 1024 * 1024, label: "10 MB" },
  logo: { bytes: 2 * 1024 * 1024, label: "2 MB" },
};

/**
 * Upload flow (STORAGE_DESIGN.md): a signed URL, then the file goes straight to storage. The key is
 * sent with the look; the server checks the image, re-encodes it and only then uses it.
 */
export async function uploadBrandImage(kind: ImageKind, file: File): Promise<string> {
  const ticket = await call(
    api.POST("/api/v1/guest-brand/upload", {
      body: { kind, content_type: file.type as (typeof IMAGE_TYPES)[number], size_bytes: file.size },
    }),
  );
  const put = await fetch(ticket.upload_url, { method: ticket.method, headers: ticket.headers, body: file });
  if (!put.ok) throw new Error("upload failed");
  return ticket.key;
}
