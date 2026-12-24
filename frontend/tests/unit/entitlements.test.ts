import { describe, expect, it } from "vitest";
import { FEATURE_LABELS, LIMIT_LABELS, limitShare, nearLimit } from "@/features/subscription/entitlements";

describe("plan limits", () => {
  it("is unlimited when the plan sets no limit", () => {
    expect(limitShare({ allowed: null, used: 40 })).toBeNull();
    expect(nearLimit({ allowed: null, used: 40 })).toBe(false);
  });

  it("shows the meter from 80% used", () => {
    expect(nearLimit({ allowed: 20, used: 15 })).toBe(false);
    expect(nearLimit({ allowed: 20, used: 16 })).toBe(true);
    expect(limitShare({ allowed: 20, used: 16 })).toBe(80);
  });

  it("caps at 100 and treats a zero allowance as full", () => {
    expect(limitShare({ allowed: 5, used: 9 })).toBe(100);
    expect(limitShare({ allowed: 0, used: 0 })).toBe(100);
    expect(nearLimit({ allowed: 0, used: 0 })).toBe(true);
  });

  it("has a label for every feature and limit", () => {
    expect(Object.values(FEATURE_LABELS).every(Boolean)).toBe(true);
    expect(Object.keys(LIMIT_LABELS)).toHaveLength(6);
  });
});

describe("pricing v5.1", () => {
  it("marks the features that aren't built yet as coming soon", async () => {
    const { COMING_SOON } = await import("@/features/subscription/entitlements");
    expect([...COMING_SOON].sort()).toEqual(["cost_sheet", "crew_post_roles", "own_domain"]);
  });

  it("names the Basic taste limits", () => {
    expect(LIMIT_LABELS.web_quotes_per_year).toBe("Web quotes a year");
    expect(LIMIT_LABELS.auto_payment_reminders_per_month).toBe("Automatic payment reminders a month");
  });
});
