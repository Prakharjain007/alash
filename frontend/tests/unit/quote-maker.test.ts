import { describe, expect, it } from "vitest";

import {
  fromContent,
  moveItem,
  removeProgram,
  saveError,
  toContent,
  twoPlaces,
  withFunctionTotal,
} from "@/features/billing/quote-editor";
import type { S } from "@/features/studio-data";

const program = (name: string, price_paise: number | null, included = false) => ({
  name,
  services: [{ count: 1, name: "Candid photographer" }],
  price_paise,
  included,
});

const content = (over: Partial<S["QuoteContent"]> = {}): S["QuoteContent"] => ({
  version: 2,
  title: "Wedding photography",
  programs: [program("Haldi", 3_000_000), program("Wedding", 7_000_000), program("Reception", null, true)],
  pricing: "per_function",
  package_price_paise: 10_000_000,
  discount_mode: "amount",
  discount_paise: 1_000_000,
  discount_percent: 10,
  gst_rate: 18,
  tax_mode: "exclusive",
  ...over,
});

describe("quote maker drafts", () => {
  it("keeps the package price and discount in step when a priced function is removed", () => {
    const d = fromContent(content());
    const haldi = d.programs[0].key;
    const after = removeProgram(d, haldi);
    expect(after.programs.map((p) => p.name)).toEqual(["Wedding", "Reception"]);
    expect(after.price).toBe("70000");
    // the amount the studio typed stays; its percentage follows the new total
    expect(after.discountAmount).toBe("10000");
    expect(after.discountPercent).toBe("14.29");
    expect(saveError(after)).toBeNull();
  });

  it("flags a discount larger than what is left after removing a function", () => {
    const d = fromContent(content({ discount_paise: 5_000_000 }));
    const after = removeProgram(d, d.programs[1].key); // only Haldi (Rs. 30,000) is left priced
    expect(after.price).toBe("30000");
    expect(saveError(after)).toMatch(/more than the package price/);
  });

  it("a percentage discount follows the function total", () => {
    const d = withFunctionTotal({
      ...fromContent(content()),
      discountMode: "percent",
      discountPercent: "10",
    });
    expect(d.discountAmount).toBe("10000");
  });

  it("saves the discount percentage to two places, halves up", () => {
    const d = { ...fromContent(content({ pricing: "package" })), discountMode: "percent" as const };
    expect(toContent({ ...d, discountPercent: "12.345" }).discount_percent).toBe(12.35);
    expect(toContent({ ...d, discountPercent: "1.005" }).discount_percent).toBe(1.01);
    expect(twoPlaces(0.125)).toBe(0.13);
  });

  it("leaves half-typed rows out of the saved quotation", () => {
    const d = fromContent(content());
    const saved = toContent({
      ...d,
      notes: [
        { key: 1, text: "  " },
        { key: 2, text: "Travel at cost" },
      ],
    });
    expect(saved.notes).toEqual(["Travel at cost"]);
  });

  it("moves rows and ignores moves off either end", () => {
    expect(moveItem(["a", "b", "c"], 0, 2)).toEqual(["b", "c", "a"]);
    expect(moveItem(["a", "b", "c"], 2, 1)).toEqual(["a", "c", "b"]);
    const same = ["a", "b"];
    expect(moveItem(same, 0, -1)).toBe(same);
    expect(moveItem(same, 1, 2)).toBe(same);
  });
});
