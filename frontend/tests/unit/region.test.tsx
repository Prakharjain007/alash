import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { PhoneInput } from "@/components/shared/phone-input";
import { displayPhone } from "@/features/clients/people";
import { formatPaise, istLocalToUtc, rupeesToPaise, utcToIstLocal } from "@/lib/format";
import { mobile, optionalMobile } from "@/lib/phone";
import { currentRegion, RegionProvider } from "@/lib/region";

/** Renders a provider so the browser-side region store is set, as the signed-in area does. */
function renderIn(country: "IN" | "US", timeZone?: string) {
  render(
    <RegionProvider country={country} timeZone={timeZone}>
      <PhoneInput aria-label="Phone" />
    </RegionProvider>,
  );
}

afterEach(() => renderIn("IN"));

describe("US pilot studio", () => {
  it("formats money in dollars and parses dollar input", () => {
    renderIn("US");
    expect(currentRegion().currency).toBe("USD");
    expect(formatPaise(250_000_00)).toBe("$250,000");
    expect(formatPaise(1_999_99)).toBe("$1,999.99");
    expect(rupeesToPaise("$2,500.50")).toBe(250_050);
  });

  it("shows +1 and sends US numbers in E.164", () => {
    renderIn("US");
    expect(screen.getAllByText("+1").length).toBeGreaterThan(0);
    expect(mobile.parse("4155550123")).toBe("+14155550123");
    expect(mobile.safeParse("1155550123").success).toBe(false); // area codes don't start with 0 or 1
    expect(optionalMobile.parse("")).toBe("");
    expect(displayPhone("+14155550123")).toBe("+1 (415) 555-0123");
  });

  it("converts datetime inputs in the studio's time zone, across daylight saving", () => {
    renderIn("US", "America/New_York");
    expect(istLocalToUtc("2026-07-01T10:00")).toBe("2026-07-01T14:00:00.000Z"); // EDT, UTC-4
    expect(istLocalToUtc("2026-12-01T10:00")).toBe("2026-12-01T15:00:00.000Z"); // EST, UTC-5
    expect(utcToIstLocal("2026-12-01T15:00:00.000Z")).toBe("2026-12-01T10:00");
  });
});

describe("India stays the default", () => {
  it("keeps rupees, +91 and IST", () => {
    renderIn("IN");
    expect(formatPaise(25_000_000)).toBe("₹2,50,000");
    expect(mobile.parse("9812345678")).toBe("+919812345678");
    expect(mobile.safeParse("4155550123").success).toBe(false);
    expect(istLocalToUtc("2026-11-09T16:30")).toBe("2026-11-09T11:00:00.000Z");
    expect(utcToIstLocal("2026-11-09T11:00:00.000Z")).toBe("2026-11-09T16:30");
  });
});
