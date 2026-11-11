import { describe, expect, it } from "vitest";

import {
  amountToPercent,
  percentToAmount,
  quoteProblems,
  quoteTotals,
} from "@/features/billing/quote-totals";

describe("quoteTotals", () => {
  it("takes the discount off the package, adds chosen add-ons, then GST on top", () => {
    // ₹2,50,000 - ₹25,000 + ₹25,000 = ₹2,50,000, + 18% = ₹2,95,000
    expect(
      quoteTotals({
        packagePaise: 25_000_000,
        discountPaise: 2_500_000,
        addOnsPaise: 2_500_000,
        gstRate: 18,
        taxMode: "exclusive",
      }),
    ).toEqual({
      netPaise: 25_000_000,
      taxablePaise: 25_000_000,
      gstPaise: 4_500_000,
      totalPaise: 29_500_000,
    });
  });

  it("takes GST out of a price that includes it", () => {
    expect(
      quoteTotals({
        packagePaise: 11_800,
        discountPaise: 0,
        addOnsPaise: 0,
        gstRate: 18,
        taxMode: "inclusive",
      }),
    ).toMatchObject({
      taxablePaise: 10_000,
      gstPaise: 1_800,
      totalPaise: 11_800,
    });
  });

  it("charges no GST when none applies", () => {
    expect(
      quoteTotals({ packagePaise: 10_000, discountPaise: 0, addOnsPaise: 0, gstRate: 18, taxMode: "none" })
        .totalPaise,
    ).toBe(10_000);
  });
});

describe("discount", () => {
  it("turns a percentage into an amount like the server", () => {
    expect(percentToAmount(25_000_000, 10)).toBe(2_500_000);
    expect(percentToAmount(1_70_000_00, 7.5)).toBe(12_75_000);
    expect(percentToAmount(333, 50)).toBe(167); // half a paisa rounds up
  });

  it("turns an amount into a percentage to two decimals", () => {
    expect(amountToPercent(25_000_000, 3_000_000)).toBe(12);
    expect(amountToPercent(30_000_00, 1_000_00)).toBe(3.33);
    expect(amountToPercent(0, 100)).toBe(0);
  });
});

describe("quoteProblems", () => {
  it("lists what's missing before sending", () => {
    expect(quoteProblems({ programs: [], packagePaise: 0 })).toEqual([
      "Add at least one program",
      "Set the package price",
    ]);
    expect(quoteProblems({ programs: [{ services: [] }], packagePaise: 100 })).toEqual([
      "List what's included in every program",
    ]);
    expect(quoteProblems({ programs: [{ services: [1] }], packagePaise: 100 })).toEqual([]);
  });
});
