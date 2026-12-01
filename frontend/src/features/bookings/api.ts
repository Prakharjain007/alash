"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { z } from "zod";

import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

/** The bookings list's filters. Keys start with "bookings" so useRefreshBookings refreshes them. */
export type BookingListFilters = {
  q: string;
  status?: S["OrderStatus"];
  crew_id?: string;
  offset: number;
};

function listQuery(f: Omit<BookingListFilters, "offset">) {
  return { q: f.q || undefined, status: f.status, crew_id: f.crew_id || undefined };
}

export function useBookingList(filters: BookingListFilters) {
  return useQuery({
    queryKey: ["bookings", "list", filters],
    queryFn: () =>
      call(
        api.GET("/api/v1/bookings", {
          params: { query: { ...listQuery(filters), offset: filters.offset, limit: 25 } },
        }),
      ),
    placeholderData: keepPreviousData,
  });
}

export function useBookingTotals(filters: Omit<BookingListFilters, "offset">) {
  return useQuery({
    queryKey: ["bookings", "totals", filters],
    queryFn: () => call(api.GET("/api/v1/bookings/totals", { params: { query: listQuery(filters) } })),
    placeholderData: keepPreviousData,
  });
}

const numberingKey = ["bookings", "numbering"] as const;

export function useBookingNumbering() {
  return useQuery({ queryKey: numberingKey, queryFn: () => call(api.GET("/api/v1/bookings/numbering")) });
}

export function useSaveBookingNumbering() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: S["NumberingIn"]) => call(api.PUT("/api/v1/bookings/numbering", { body })),
    onSuccess: (data) => qc.setQueryData(numberingKey, data),
  });
}

/** "Priya & Arjun wedding" from the couple's first names (the server does the same for an empty title). */
export function suggestedTitle(bride: string, groom: string): string {
  const names = [bride, groom].map((n) => n.trim().split(/\s+/)[0]).filter(Boolean);
  return names.length ? `${names.join(" & ")} wedding` : "";
}

/** Optional maps link for the crew's directions; the server checks it the same way. */
export const mapUrl = z
  .string()
  .trim()
  .max(500)
  .refine((v) => v === "" || /^https?:\/\/[^\s/]+\S*$/i.test(v), "Paste a link that starts with https://");
