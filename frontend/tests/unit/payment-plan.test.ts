import { describe, expect, it } from "vitest";

import { planBadgeLabel } from "@/features/billing/payment-plan";

const item = (status: "paid" | "part_paid" | "due" | "overdue", paid: number) => ({
  id: "i",
  label: "Advance",
  due_on: "2026-12-01",
  amount_paise: 50_000_00,
  paid_paise: paid,
  status,
});

describe("planBadgeLabel", () => {
  it("names the money still owed on an overdue instalment that is part paid", () => {
    expect(planBadgeLabel(item("overdue", 20_000_00))).toMatch(/30,000.*overdue/);
    expect(planBadgeLabel(item("overdue", 0))).toBe("Overdue");
  });

  it("shows what has come in on a part-paid instalment", () => {
    expect(planBadgeLabel(item("part_paid", 20_000_00))).toMatch(/20,000.*paid/);
    expect(planBadgeLabel(item("paid", 50_000_00))).toBe("Paid");
    expect(planBadgeLabel(item("due", 0))).toBe("Due");
  });
});
