import { describe, expect, it } from "vitest";

import { NO_FILTERS, matchesFilters, matchesStatus, type Lead } from "@/features/crm/leads";
import { toIsoDate } from "@/lib/format";

function lead(over: Partial<Lead> = {}): Lead {
  return {
    id: "1",
    name: "Asha Rao",
    phone: "+919800000001",
    email: "asha@example.test",
    event_date: null,
    message: "Two-day wedding in Jaipur",
    source: "profile",
    source_ref: null,
    service: "Wedding photography",
    slot: null,
    status: "new",
    client_id: null,
    created_at: new Date().toISOString(),
    next_follow_up: null,
    ...over,
  };
}

function inDays(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return toIsoDate(d);
}

describe("lead filters", () => {
  it("groups new and contacted as open, and closed as its own status", () => {
    expect(matchesStatus(lead({ status: "contacted" }), "open")).toBe(true);
    expect(matchesStatus(lead({ status: "closed" }), "open")).toBe(false);
    expect(matchesStatus(lead({ status: "closed" }), "closed")).toBe(true);
    expect(matchesStatus(lead({ status: "converted" }), "all")).toBe(true);
  });

  it("searches name, service and message, and phone digits", () => {
    expect(matchesFilters(lead(), { ...NO_FILTERS, q: "jaipur" })).toBe(true);
    expect(matchesFilters(lead(), { ...NO_FILTERS, q: "98000" })).toBe(true);
    expect(matchesFilters(lead(), { ...NO_FILTERS, q: "goa" })).toBe(false);
  });

  it("filters by when the enquiry came in", () => {
    const old = lead({ created_at: new Date(Date.now() - 40 * 86_400_000).toISOString() });
    expect(matchesFilters(old, { ...NO_FILTERS, received: "30" })).toBe(false);
    expect(matchesFilters(old, { ...NO_FILTERS, received: "90" })).toBe(true);
  });

  it("filters by event date window, past and missing dates", () => {
    const soon = lead({ event_date: inDays(10) });
    const later = lead({ event_date: inDays(60) });
    const past = lead({ event_date: inDays(-5) });
    expect(matchesFilters(soon, { ...NO_FILTERS, event: "30" })).toBe(true);
    expect(matchesFilters(later, { ...NO_FILTERS, event: "30" })).toBe(false);
    expect(matchesFilters(later, { ...NO_FILTERS, event: "upcoming" })).toBe(true);
    expect(matchesFilters(past, { ...NO_FILTERS, event: "past" })).toBe(true);
    expect(matchesFilters(lead(), { ...NO_FILTERS, event: "none" })).toBe(true);
    expect(matchesFilters(soon, { ...NO_FILTERS, event: "none" })).toBe(false);
  });

  it("filters by source", () => {
    expect(matchesFilters(lead(), { ...NO_FILTERS, source: "gallery" })).toBe(false);
    expect(matchesFilters(lead(), { ...NO_FILTERS, source: "profile" })).toBe(true);
  });
});
