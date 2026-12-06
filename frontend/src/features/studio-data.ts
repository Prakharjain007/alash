"use client";

/**
 * TanStack Query hooks for studio data. Every call goes through the generated client, so
 * request and response types come from backend/openapi.json (ADR 0010).
 */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

export type S = components["schemas"];

export const keys = {
  studio: ["studio"] as const,
  clients: (q: string, offset: number, stage?: string) => ["clients", q, offset, stage ?? "all"] as const,
  allClients: ["clients"] as const,
  crew: (inactive: boolean) => ["crew", inactive] as const,
  allCrew: ["crew"] as const,
  members: ["team", "members"] as const,
  invitations: ["team", "invitations"] as const,
  bookings: (filters: object) => ["bookings", filters] as const,
  allBookings: ["bookings"] as const,
  booking: (id: string) => ["booking", id] as const,
  calendar: (start: string, end: string) => ["calendar", start, end] as const,
  allCalendar: ["calendar"] as const,
};

// --- studio -------------------------------------------------------------------------------

export function useStudio() {
  // Logo URLs are signed for an hour; refetch well before that.
  return useQuery({
    queryKey: keys.studio,
    queryFn: () => call(api.GET("/api/v1/studios/current")),
    staleTime: 30 * 60_000,
  });
}

// --- clients ------------------------------------------------------------------------------

export type ClientStage = "booked" | "query" | "cancelled" | "none";

export function useClients(
  q: string,
  offset = 0,
  limit = 25,
  stage?: ClientStage,
  status?: S["ClientOut"]["status"],
) {
  return useQuery({
    queryKey: [...keys.clients(q, offset, stage), status ?? "any"],
    queryFn: () =>
      call(
        api.GET("/api/v1/clients", {
          params: { query: { q: q || undefined, offset, limit, stage, status } },
        }),
      ),
    placeholderData: keepPreviousData,
  });
}

export function useSaveClient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id?: string; body: S["ClientCreate"] }) =>
      id
        ? call(api.PATCH("/api/v1/clients/{client_id}", { params: { path: { client_id: id } }, body }))
        : call(api.POST("/api/v1/clients", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.allClients }),
  });
}

export function useDeleteClient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      call(api.DELETE("/api/v1/clients/{client_id}", { params: { path: { client_id: id } } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.allClients }),
  });
}

// --- crew ---------------------------------------------------------------------------------

export function useCrew(includeInactive = false, enabled = true) {
  return useQuery({
    queryKey: keys.crew(includeInactive),
    queryFn: () =>
      call(api.GET("/api/v1/crew", { params: { query: { include_inactive: includeInactive } } })),
    enabled,
  });
}

export function useSaveCrew() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id?: string; body: S["CrewUpdate"] }) =>
      id
        ? call(api.PATCH("/api/v1/crew/{crew_id}", { params: { path: { crew_id: id } }, body }))
        : call(api.POST("/api/v1/crew", { body: body as S["CrewCreate"] })),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.allCrew }),
  });
}

export function useDeleteCrew() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      call(api.DELETE("/api/v1/crew/{crew_id}", { params: { path: { crew_id: id } } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.allCrew }),
  });
}

// --- team ---------------------------------------------------------------------------------

export function useMembers() {
  return useQuery({ queryKey: keys.members, queryFn: () => call(api.GET("/api/v1/team/members")) });
}

export function useInvitations(enabled: boolean) {
  return useQuery({
    queryKey: keys.invitations,
    queryFn: () => call(api.GET("/api/v1/team/invitations")),
    enabled,
  });
}

// --- bookings -----------------------------------------------------------------------------

export type BookingFilters = { q: string; status?: S["OrderStatus"]; offset: number; client_id?: string };

export function useBookings(filters: BookingFilters) {
  return useQuery({
    queryKey: keys.bookings(filters),
    queryFn: () =>
      call(
        api.GET("/api/v1/bookings", {
          params: {
            query: {
              q: filters.q || undefined,
              status: filters.status,
              client_id: filters.client_id,
              offset: filters.offset,
              limit: 25,
            },
          },
        }),
      ),
    placeholderData: keepPreviousData,
  });
}

export function useBooking(id: string, enabled = true) {
  return useQuery({
    queryKey: keys.booking(id),
    queryFn: () => call(api.GET("/api/v1/bookings/{order_id}", { params: { path: { order_id: id } } })),
    enabled: enabled && Boolean(id),
  });
}

export function useCalendar(start: string, end: string) {
  return useQuery({
    queryKey: keys.calendar(start, end),
    queryFn: () => call(api.GET("/api/v1/calendar", { params: { query: { start, end } } })),
    placeholderData: keepPreviousData,
  });
}

/** What else is due on each day (payments, tasks, selection deadlines, gallery expiry), for the calendar. */
export function useCalendarLayers(start: string, end: string) {
  return useQuery({
    queryKey: [...keys.calendar(start, end), "layers"],
    queryFn: () => call(api.GET("/api/v1/calendar/layers", { params: { query: { start, end } } })),
    placeholderData: keepPreviousData,
  });
}

/** Counts for the cards above the client list. */
export function useClientSummary() {
  return useQuery({
    queryKey: ["clients", "summary"],
    queryFn: () => call(api.GET("/api/v1/clients/summary", {})),
  });
}

/** Call after any booking change so lists, the calendar and the detail view agree. */
export function useRefreshBookings() {
  const qc = useQueryClient();
  return (booking?: S["OrderOut"]) => {
    if (booking) qc.setQueryData(keys.booking(booking.id), booking);
    void qc.invalidateQueries({ queryKey: keys.allBookings });
    void qc.invalidateQueries({ queryKey: keys.allCalendar });
  };
}
