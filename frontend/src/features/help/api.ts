"use client";

import { queryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

export const HELP_QUESTIONS_KEY = ["support", "questions"] as const;

/** Questions this studio has asked the Studio Slate team, with their answers. */
export function helpQuestionsOptions() {
  return queryOptions({
    queryKey: HELP_QUESTIONS_KEY,
    queryFn: () => call(api.GET("/api/v1/support/questions")),
  });
}
