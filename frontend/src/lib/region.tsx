"use client";

import { createContext, useContext, type ReactNode } from "react";

/**
 * Where a studio works (backend app/core/region.py). The country sets the currency, phone code, tax
 * style and default time zone. India is the default; the US is a pilot.
 *
 * Two ways in:
 * - `useRegion()` (React context) for anything rendered on the server too: labels, the phone prefix.
 * - `currentRegion()` (set by <RegionProvider> in the browser only) for plain helpers such as
 *   formatPaise() and the phone rules in Zod schemas. Those only run on data fetched in the browser.
 *   The server never stores it, so one studio's region can't leak into another request.
 */
export type Country = "IN" | "US";

export type Region = {
  country: Country;
  currency: "INR" | "USD";
  symbol: string;
  locale: string;
  dialCode: string;
  timeZone: string;
  /** India: GST slabs with CGST/SGST/IGST. Elsewhere: one plain tax rate. */
  gst: boolean;
  mobile: RegExp;
  mobileMessage: string;
  mobilePlaceholder: string;
};

export const REGIONS: Record<Country, Omit<Region, "timeZone"> & { defaultTimeZone: string }> = {
  IN: {
    country: "IN",
    currency: "INR",
    symbol: "₹",
    locale: "en-IN",
    dialCode: "+91",
    defaultTimeZone: "Asia/Kolkata",
    gst: true,
    mobile: /^[6-9]\d{9}$/,
    mobileMessage: "Enter a 10-digit mobile number",
    mobilePlaceholder: "e.g. 98765 43210",
  },
  US: {
    country: "US",
    currency: "USD",
    symbol: "$",
    locale: "en-US",
    dialCode: "+1",
    defaultTimeZone: "America/New_York",
    gst: false,
    mobile: /^[2-9]\d{2}[2-9]\d{6}$/,
    mobileMessage: "Enter a 10-digit US phone number",
    mobilePlaceholder: "e.g. 415 555 0123",
  },
};

export const COUNTRY_NAMES: Record<Country, string> = { IN: "India", US: "United States" };

/** Time zones a studio can pick, per country (IANA names). */
export const TIME_ZONES: Record<Country, { value: string; label: string }[]> = {
  IN: [{ value: "Asia/Kolkata", label: "India (IST)" }],
  US: [
    { value: "America/New_York", label: "Eastern" },
    { value: "America/Chicago", label: "Central" },
    { value: "America/Denver", label: "Mountain" },
    { value: "America/Phoenix", label: "Arizona" },
    { value: "America/Los_Angeles", label: "Pacific" },
    { value: "America/Anchorage", label: "Alaska" },
    { value: "Pacific/Honolulu", label: "Hawaii" },
  ],
};

export function makeRegion(country: Country | null | undefined, timeZone?: string | null): Region {
  const base = REGIONS[country ?? "IN"] ?? REGIONS.IN;
  const { defaultTimeZone, ...rest } = base;
  return { ...rest, timeZone: timeZone || defaultTimeZone };
}

const INDIA = makeRegion("IN");
let current: Region = INDIA;

/** The signed-in studio's (or public page's) region, for plain helpers. India until a provider sets it. */
export function currentRegion(): Region {
  return current;
}

/**
 * Browser only (see the note at the top). Called while the provider renders, before its children,
 * so they format with the right region on their first render; an effect would run too late.
 * Idempotent: the same props always store the same region.
 */
function remember(region: Region) {
  if (typeof window !== "undefined") current = region;
}

const RegionContext = createContext<Region>(INDIA);

export function RegionProvider({
  country,
  timeZone,
  children,
}: {
  country: Country | null | undefined;
  timeZone?: string | null;
  children: ReactNode;
}) {
  const region = makeRegion(country, timeZone);
  remember(region);
  return <RegionContext.Provider value={region}>{children}</RegionContext.Provider>;
}

export function useRegion(): Region {
  return useContext(RegionContext);
}

/** Session key holding the studio name typed at sign-up, when creating the studio there failed. */
export const PENDING_STUDIO_KEY = "studio-slate:pending-studio-name";

/** A first guess for a new studio: US if the browser's time zone is in the Americas, else India. */
export function guessCountry(): Country {
  try {
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone ?? "";
    return zone.startsWith("America/") || zone === "Pacific/Honolulu" ? "US" : "IN";
  } catch {
    return "IN";
  }
}
