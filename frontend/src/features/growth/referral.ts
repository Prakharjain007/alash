"use client";

import { useSearchParams } from "next/navigation";
import { useEffect } from "react";

const KEY = "referral_code";

/** Keeps a `?ref=` code from the sign-up link until the studio is created (per-browser convenience only). */
export function RememberReferral() {
  const ref = useSearchParams().get("ref");
  useEffect(() => {
    if (!ref || !/^[A-Za-z0-9_-]{4,12}$/.test(ref)) return;
    try {
      localStorage.setItem(KEY, ref);
    } catch {
      // storage blocked: the referral is simply not applied
    }
  }, [ref]);
  return null;
}

export function takeReferral(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

export function clearReferral() {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // ignore
  }
}
