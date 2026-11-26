import { z } from "zod";

import { currentRegion, type Region } from "@/lib/region";

/**
 * Mobile numbers. Forms collect the 10 local digits; the API stores E.164. The country code comes
 * from the studio's region: +91 (India, numbers start 6-9) or +1 (US pilot). The schemas below send
 * E.164, so the server never has to guess the country of a bare number.
 */
export const MOBILE_MESSAGE = "Enter a 10-digit mobile number";

export function isMobile(value: string, region: Region = currentRegion()): boolean {
  return region.mobile.test(value.trim());
}

/** "9812345678" → "+919812345678" (India) or "4155550123" → "+14155550123" (US). */
export function toE164(local: string, region: Region = currentRegion()): string {
  return `${region.dialCode}${local.trim()}`;
}

export const mobile = z
  .string()
  .trim()
  .superRefine((v, ctx) => {
    if (!isMobile(v)) ctx.addIssue({ code: "custom", message: currentRegion().mobileMessage });
  })
  .transform((v) => toE164(v));

export const optionalMobile = z
  .string()
  .trim()
  .superRefine((v, ctx) => {
    if (v !== "" && !isMobile(v)) ctx.addIssue({ code: "custom", message: currentRegion().mobileMessage });
  })
  .transform((v) => (v === "" ? "" : toE164(v)));

/** "+919812345678", "+14155550123" or "98123 45678" → the 10 local digits (for form defaults). */
export function toLocalMobile(value: string | null | undefined): string {
  if (!value) return "";
  const digits = value.replace(/\D/g, "");
  return digits.length > 10 ? digits.slice(-10) : digits;
}
