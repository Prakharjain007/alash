"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

export const galleryKeys = {
  gallery: (orderId: string) => ["gallery", orderId] as const,
  picks: (orderId: string) => ["gallery", orderId, "picks"] as const,
  people: (orderId: string) => ["gallery", orderId, "people"] as const,
  insights: (orderId: string) => ["gallery", orderId, "insights"] as const,
};

/** Selectors with an open selection and no new pick for a week (Today view). */
export function useStalledSelections(enabled = true) {
  return useQuery({
    queryKey: ["gallery", "stalled"],
    enabled,
    queryFn: () => call(api.GET("/api/v1/galleries/stalled")),
  });
}

/** `live` keeps it current (every 30 s) while a studio watches selectors submit. */
export function useGallery(orderId: string, live = false) {
  return useQuery({
    queryKey: galleryKeys.gallery(orderId),
    queryFn: () =>
      call(api.GET("/api/v1/galleries/orders/{order_id}", { params: { path: { order_id: orderId } } })),
    refetchInterval: live ? 30_000 : false,
  });
}

export function useUpdateGallery(orderId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<S["GallerySettingsIn"]>) =>
      call(
        api.PATCH("/api/v1/galleries/orders/{order_id}", {
          params: { path: { order_id: orderId } },
          body: { clear_deadline: false, clear_pick_limit: false, ...body },
        }),
      ),
    onSuccess: (data) => qc.setQueryData(galleryKeys.gallery(orderId), data),
  });
}

export function usePeople(orderId: string, enabled = true) {
  return useQuery({
    queryKey: galleryKeys.people(orderId),
    queryFn: () =>
      call(
        api.GET("/api/v1/galleries/orders/{order_id}/people", { params: { path: { order_id: orderId } } }),
      ),
    enabled,
  });
}

export function useInsights(orderId: string) {
  return useQuery({
    queryKey: galleryKeys.insights(orderId),
    queryFn: () =>
      call(api.GET("/api/v1/analytics/orders/{order_id}", { params: { path: { order_id: orderId } } })),
  });
}

export const THEMES: { value: S["Theme"]; label: string }[] = [
  { value: "classic", label: "Classic (white)" },
  { value: "marigold", label: "Marigold" },
  { value: "night", label: "Night" },
  { value: "pastel", label: "Pastel" },
  { value: "editorial", label: "Editorial" },
  { value: "film", label: "Film strip" },
  { value: "haldi", label: "Haldi (turmeric yellow)" },
  { value: "mehendi", label: "Mehendi (henna green)" },
  { value: "rani", label: "Rani pink" },
  { value: "peacock", label: "Peacock (teal)" },
  { value: "royal", label: "Royal (maroon and gold)" },
];
