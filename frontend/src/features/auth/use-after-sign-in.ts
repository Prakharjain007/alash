"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter, useSearchParams } from "next/navigation";

import type { Me } from "./me-context";

/** Sends a freshly signed-in user to `?next=` (same-site paths only) or the right starting page. */
export function useAfterSignIn(): (me: Me) => void {
  const router = useRouter();
  const params = useSearchParams();
  const queryClient = useQueryClient();
  return (me) => {
    // Anything cached while signed out (e.g. "no session" on an invitation page) is now wrong.
    queryClient.clear();
    const next = params.get("next");
    const safeNext = next && next.startsWith("/") && !next.startsWith("//") ? next : null;
    const fallback = me.active_studio ? "/dashboard" : "/onboarding";
    router.replace(safeNext ?? fallback);
    router.refresh();
  };
}
