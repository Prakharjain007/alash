import type { components } from "@/lib/api/schema";
import { formatPaise } from "@/lib/format";

export type Plan = components["schemas"]["PlanOut"];
export type Pack = components["schemas"]["PackOut"];

const PER: Record<string, string> = { year: "a year", month: "a month" };
const INTERVAL_LABEL: Record<string, string> = { year: "Yearly", month: "Monthly" };
const INTERVAL_SENTENCE: Record<string, string> = { year: "yearly", month: "monthly" };

export type PriceView =
  { kind: "tba" } | { kind: "free" } | { kind: "paid"; amount: string; per: string; gstLine: string };

/**
 * How a price reads on the site. Prices always come from the API; a seeded placeholder is never
 * shown as a number (pricing isn't decided yet).
 */
export function priceView(p: {
  price_paise: number | null;
  gst_paise: number | null;
  price_placeholder: boolean;
  interval?: string;
}): PriceView {
  if (p.price_placeholder || p.price_paise === null) return { kind: "tba" };
  if (p.price_paise === 0) return { kind: "free" };
  const gst = p.gst_paise ?? 0;
  return {
    kind: "paid",
    amount: formatPaise(p.price_paise),
    per: p.interval ? (PER[p.interval] ?? "") : "",
    gstLine: gst
      ? `plus ${formatPaise(gst)} GST, ${formatPaise(p.price_paise + gst)} in all`
      : "No GST added",
  };
}

/** "Yearly" for the billing toggle. */
export function intervalLabel(interval: string): string {
  return INTERVAL_LABEL[interval] ?? interval;
}

/** "yearly" inside a sentence. */
export function intervalSentence(interval: string): string {
  return INTERVAL_SENTENCE[interval] ?? `every ${interval}`;
}

/** The distinct billing intervals in the catalogue, in the order they first appear. */
export function intervalsOf(plans: Plan[]): string[] {
  return [...new Set(plans.map((p) => p.interval))];
}

/** Weddings with a live gallery at the same time. */
export function liveLimit(p: Plan): string {
  return p.max_active_events === null ? "Unlimited" : String(p.max_active_events);
}

/** Guest face-search events included in the plan. */
export function aiLimit(p: Plan): string {
  return p.ai_events_included ? `${p.ai_events_included} included` : "Add a pack";
}

/** How long a gallery stays up: "30 days", "1 year". */
export function galleryLength(days: number): string {
  if (days >= 365 && days % 365 === 0) {
    const years = days / 365;
    return `${years} ${years === 1 ? "year" : "years"}`;
  }
  return `${days} ${days === 1 ? "day" : "days"}`;
}

/** The plan in the middle of the row is the featured one (the last when there are only two). */
export function featuredIndex(count: number): number {
  if (count < 2) return -1;
  return count === 2 ? 1 : Math.floor(count / 2);
}
