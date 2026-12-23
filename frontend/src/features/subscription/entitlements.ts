import type { components } from "@/lib/api/schema";
import { useSubscription } from "./api";

export type Feature = components["schemas"]["Feature"];
export type LimitKey =
  "weddings_per_year" | "spotlight_events_per_year" | "whatsapp_auto_per_month" | "ai_fill_per_month";
type Usage = components["schemas"]["LimitUsage"];

/** What each plan switch unlocks, in the words the studio and the admin see. */
export const FEATURE_LABELS: Record<Feature, string> = {
  document_builder: "Quotation and invoice builder",
  web_quote: "Web quote",
  enquiry_followups: "Enquiry follow-up tasks",
  auto_payment_reminders: "Automatic payment reminders",
  auto_selection_reminders: "Automatic selection reminders",
  finance_reports: "GST report, CA export and credit notes",
  team_logins: "Team logins",
  team_roles: "Photographer and editor roles",
  crew_post_roles: "Crew manager and post manager roles",
  crew_payouts: "Crew payouts",
  cost_sheet: "Booking cost sheet",
  desktop_app: "Desktop culling app",
  desktop_ai_edit: "Desktop AI Edit and Retouch",
  white_label: "White label",
  client_branding: "Your logo and colours on galleries and Spotlight",
  own_domain: "Own domain",
  ai_credit_addon: "Extra AI credits to buy",
};

export const FEATURES = Object.keys(FEATURE_LABELS) as Feature[];

export const LIMIT_LABELS: Record<LimitKey, string> = {
  weddings_per_year: "Weddings with galleries a year",
  spotlight_events_per_year: "Spotlight events a year",
  whatsapp_auto_per_month: "Automatic WhatsApp messages a month",
  ai_fill_per_month: "AI credits a month",
};

export const LIMITS = Object.keys(LIMIT_LABELS) as LimitKey[];

/** Share of a limit used, 0–100; null when the limit is unlimited. */
export function limitShare(u: Pick<Usage, "allowed" | "used">): number | null {
  if (u.allowed == null) return null;
  if (u.allowed <= 0) return 100;
  return Math.min(100, Math.round((u.used / u.allowed) * 100));
}

/** Meters show from 80% used, so a studio sees a limit coming before it is refused. */
export const NEAR_LIMIT = 80;

export function nearLimit(u: Pick<Usage, "allowed" | "used">): boolean {
  const share = limitShare(u);
  return share !== null && share >= NEAR_LIMIT;
}

/** The studio's plan features (with add-ons) and limit usage, from the subscription. */
export function useEntitlements() {
  const q = useSubscription();
  const e = q.data?.entitlements;
  return {
    isPending: q.isPending,
    has: (f: Feature) => !e || e.features.includes(f),
    limits: e?.limits ?? [],
  };
}
