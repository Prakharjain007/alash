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
