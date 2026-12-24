import { describe, expect, it } from "vitest";
import type { S } from "@/features/studio-data";
import { aiCreditsView } from "@/features/subscription/ai-credits";

const pack = {
  id: "p1",
  code: "assistant_500",
  name: "500 AI credits",
  events: 500,
  price_paise: 49900,
  gst_paise: 8982,
  price_placeholder: false,
  on_sale: true,
} as S["PackOut"];

function credits(over: Partial<S["AiCreditsOut"]>): S["AiCreditsOut"] {
  return {
    used: 37,
    monthly_limit: 300,
    addon_balance: 0,
    resets_on: "2027-01-01",
    can_buy_addon: true,
    addon_pack: pack,
    upgrade_to: null,
    ...over,
  };
}

describe("AI credits bar", () => {
  it("reads used of limit with the reset date", () => {
    const v = aiCreditsView(credits({}));
    expect(v.label).toBe("37 of 300 credits used, resets 1 Jan");
    expect(v.tone).toBe("brand");
    expect(v.share).toBe(12);
    expect(v.offer).toBeNull();
  });

  it("turns amber from 80%", () => {
    expect(aiCreditsView(credits({ used: 239 })).tone).toBe("brand");
    expect(aiCreditsView(credits({ used: 240 })).tone).toBe("warning");
  });

  it("offers the add-on pack at 100% on plans that can buy it, priced from config", () => {
    const v = aiCreditsView(credits({ used: 300 }));
    expect(v.tone).toBe("danger");
    expect(v.offer).toEqual({ kind: "addon", label: "Add 500 credits, ₹499" });
  });

  it("points Free and Starter to the plans instead", () => {
    const v = aiCreditsView(credits({ used: 20, monthly_limit: 20, can_buy_addon: false, addon_pack: null }));
    expect(v.offer).toEqual({ kind: "plans", label: "See plans" });
  });

  it("isn't exhausted while add-on credits are left", () => {
    const v = aiCreditsView(credits({ used: 300, addon_balance: 120 }));
    expect(v.offer).toBeNull();
    expect(v.tone).toBe("warning");
    expect(v.extra).toBe("120 extra credits left");
  });

  it("has no bar on unlimited plans", () => {
    const v = aiCreditsView(credits({ monthly_limit: null }));
    expect(v.share).toBeNull();
    expect(v.label).toBe("37 credits used, unlimited");
  });
});
