import { describe, expect, it } from "vitest";

import {
  formatDate,
  formatDisplayName,
  formatPaise,
  formatShortDate,
  formatTime,
  paiseToRupeesInput,
  rupeesToPaise,
  whatsappLink,
} from "@/lib/format";

describe("money", () => {
  it("formats paise as Indian rupees", () => {
    expect(formatPaise(25_000_000)).toBe("₹2,50,000");
    expect(formatPaise(12_345)).toBe("₹123.45");
    expect(formatPaise(2_500_050)).toBe("₹25,000.50");
    expect(formatPaise(null)).toBe("—");
  });

  it("parses rupee input to integer paise without float errors", () => {
    expect(rupeesToPaise("2,50,000")).toBe(25_000_000);
    expect(rupeesToPaise("₹ 1999.5")).toBe(199_950);
    expect(rupeesToPaise("0.29")).toBe(29);
    expect(rupeesToPaise("")).toBeNull();
    expect(rupeesToPaise("12.345")).toBeNull();
    expect(rupeesToPaise("abc")).toBeNull();
  });

  it("round-trips paise to the input format", () => {
    expect(paiseToRupeesInput(25_000_000)).toBe("250000");
    expect(paiseToRupeesInput(199_950)).toBe("1999.50");
    expect(paiseToRupeesInput(null)).toBe("");
  });
});

describe("dates and times", () => {
  it("never shifts calendar dates across timezones", () => {
    expect(formatDate("2026-12-12")).toBe("12 Dec 2026");
    expect(formatShortDate("2026-12-12")).toEqual({ day: "12", month: "Dec", weekday: "Sat", year: "2026" });
  });

  it("formats times in 12-hour style", () => {
    expect(formatTime("19:00:00")).toBe("7 pm");
    expect(formatTime("10:30")).toBe("10:30 am");
    expect(formatTime("00:00")).toBe("12 am");
    expect(formatTime(null)).toBe("");
  });
});

it("builds a WhatsApp link from an E.164 number", () => {
  expect(whatsappLink("+919812345678", "Haldi at 10 am")).toBe(
    "https://wa.me/919812345678?text=Haldi%20at%2010%20am",
  );
});

it("normalizes display names across casing and spacing without stripping punctuation", () => {
  expect(formatDisplayName("  SHUBHI   wedding  ")).toBe("Shubhi Wedding");
  expect(formatDisplayName("éLodie o’NEIL-kHAN")).toBe("Élodie O’Neil-Khan");
  expect(formatDisplayName("अंजलि & ROHAN")).toBe("अंजलि & Rohan");
});
