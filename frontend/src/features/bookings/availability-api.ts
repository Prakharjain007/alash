"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

const KEY = ["availability"] as const;

/** Booked and held functions per day against each day's limit, for date pickers. */
export function useAvailabilityDays(start: string, end: string, enabled = true) {
  return useQuery({
    queryKey: [...KEY, "days", start, end],
    enabled,
    queryFn: () => call(api.GET("/api/v1/availability/days", { params: { query: { start, end } } })),
    placeholderData: keepPreviousData,
  });
}

/** The studio's functions-per-day limit and its closed or limited dates from today on. */
export function useAvailabilitySettings() {
  return useQuery({
    queryKey: [...KEY, "settings"],
    queryFn: () => call(api.GET("/api/v1/availability/settings", {})),
  });
}

function useAvailabilityMutation<T>(fn: (input: T) => Promise<S["AvailabilitySettingsOut"] | void>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }),
  });
}

export function useSetFunctionsPerDay() {
  return useAvailabilityMutation((functions_per_day: number | null) =>
    call(api.PUT("/api/v1/availability/settings", { body: { functions_per_day } })),
  );
}

export function useSetDayLimit() {
  return useAvailabilityMutation(
    ({ day, max_functions, note }: { day: string; max_functions: number; note: string | null }) =>
      call(
        api.PUT("/api/v1/availability/limits/{day}", {
          params: { path: { day } },
          body: { max_functions, note },
        }),
      ),
  );
}

export function useRemoveDayLimit() {
  return useAvailabilityMutation((day: string) =>
    call(api.DELETE("/api/v1/availability/limits/{day}", { params: { path: { day } } })),
  );
}

export type DayState = "free" | "hold" | "booked" | "limited" | "full" | "closed";

/**
 * How a day reads in a date picker. Only booked functions on a fixed date count toward the limit;
 * queries and pencilled dates are holds. A closed or full day can still be picked (it only warns).
 */
export function dayState(day: S["DayCount"] | undefined): DayState {
  if (!day) return "free";
  if (day.closed) return "closed";
  if (day.limit !== null && day.booked >= day.limit) return "full";
  if (day.limit !== null && day.booked > 0) return "limited";
  if (day.booked > 0) return "booked";
  if (day.held > 0) return "hold";
  return "free";
}

/**
 * Which crew are already on another booking on `date` (crew id → "Function: Booking"), checked for
 * every given crew member before anyone is picked, so pickers can say "busy" up front. Advisory
 * only: saving still runs the server's clash check. The API takes 30 crew per item, so ids go in
 * chunks (at most 20 items, i.e. 600 crew).
 */
export function useCrewBusy({
  date,
  crewIds,
  excludeOrderId,
  functionId,
  tentative = false,
}: {
  date: string | null | undefined;
  crewIds: string[];
  excludeOrderId?: string;
  functionId?: string;
  tentative?: boolean;
}): Map<string, string> {
  const day = date && /^\d{4}-\d{2}-\d{2}$/.test(date) ? date : null;
  const busy = useQuery({
    queryKey: ["crew-busy", excludeOrderId ?? null, functionId ?? null, day, tentative, crewIds.join(",")],
    enabled: day !== null && crewIds.length > 0,
    staleTime: 30_000,
    queryFn: () =>
      call(
        api.POST("/api/v1/bookings/availability", {
          body: {
            exclude_order_id: excludeOrderId ?? null,
            functions: Array.from({ length: Math.min(20, Math.ceil(crewIds.length / 30)) }, (_, i) => ({
              function_id: functionId ?? null,
              event_date: day,
              date_tentative: tentative,
              crew_ids: crewIds.slice(i * 30, i * 30 + 30),
            })),
          },
        }),
      ),
  });
  const found = new Map<string, string>();
  if (day === null) return found;
  for (const c of busy.data?.clashes ?? []) {
    if (c.type === "crew" && c.crew_member_id && !found.has(c.crew_member_id))
      found.set(
        c.crew_member_id,
        `${c.other_function_name}: ${c.other_order_title}${c.tentative ? " (query)" : ""}`,
      );
  }
  return found;
}
