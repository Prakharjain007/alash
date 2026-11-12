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
    const safeNext = sameSitePath(params.get("next"));
    const fallback = me.active_studio ? "/dashboard" : "/onboarding";
    router.replace(safeNext ?? fallback);
    router.refresh();
  };
}

/**
 * `next` only when it is a path on this site. Browsers read "\\" as "/", so "/\evil.com" would
 * leave the app; resolving against our origin and comparing catches that and every other trick.
 */
export function sameSitePath(next: string | null): string | null {
  if (!next || !next.startsWith("/") || next.includes("\\")) return null;
  try {
    const url = new URL(next, window.location.origin);
    return url.origin === window.location.origin ? `${url.pathname}${url.search}${url.hash}` : null;
  } catch {
    return null;
  }
}
