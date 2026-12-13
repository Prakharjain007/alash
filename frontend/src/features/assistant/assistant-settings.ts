"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

type Preferences = components["schemas"]["AssistantPreferences"];
const defaults: Required<Preferences> = {
  reply_language: "auto",
  speech_language: "auto",
  studio_check_in: false,
};

export function useAssistantSettings(identity: string | undefined, visible: boolean) {
  const queries = useQueryClient();
  const key = ["assistant-settings", identity];
  const preferences = useQuery({
    queryKey: key,
    enabled: Boolean(identity && visible),
    staleTime: 60_000,
    queryFn: ({ signal }) => call(api.GET("/api/v1/assistant/preferences", { signal })),
  });
  const value = { ...defaults, ...preferences.data };
  const checkIn = useQuery({
    queryKey: ["assistant-check-in", identity],
    enabled: Boolean(identity && visible && value.studio_check_in),
    staleTime: 120_000,
    queryFn: ({ signal }) => call(api.GET("/api/v1/assistant/check-in", { signal })),
  });
  const save = useMutation({
    mutationFn: (change: Partial<Preferences>) =>
      call(api.PUT("/api/v1/assistant/preferences", { body: { ...value, ...change } })),
    onSuccess: (preferences) => queries.setQueryData(key, preferences),
  });
  return { value, checkIn: value.studio_check_in ? checkIn.data : undefined, save };
}
