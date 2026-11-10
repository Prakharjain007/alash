import { z } from "zod";

/**
 * Indian mobile numbers: exactly 10 digits starting 6-9. Forms collect the 10 digits; the API stores
 * E.164 (+91…). Stored values are shown back as their 10 local digits.
 */
export const MOBILE_MESSAGE = "Enter a 10-digit mobile number";
const MOBILE = /^[6-9]\d{9}$/;

export const mobile = z.string().trim().regex(MOBILE, MOBILE_MESSAGE);
export const optionalMobile = z
  .string()
  .trim()
  .refine((v) => v === "" || MOBILE.test(v), MOBILE_MESSAGE);

/** "+919812345678" or "98123 45678" → "9812345678" (for form defaults). */
export function toLocalMobile(value: string | null | undefined): string {
  if (!value) return "";
  const digits = value.replace(/\D/g, "");
  return digits.length > 10 ? digits.slice(-10) : digits;
}
