import { describe, expect, it } from "vitest";

import { dayState } from "@/features/bookings/availability-api";

const day = (over: Partial<Parameters<typeof dayState>[0] & object> = {}) => ({
  day: "2027-03-14",
  booked: 0,
  held: 0,
  limit: null,
  closed: false,
  note: null,
  ...over,
});

describe("dayState", () => {
  it("reads free, hold and booked without a limit", () => {
    expect(dayState(undefined)).toBe("free");
    expect(dayState(day({ held: 2 }))).toBe("hold");
    expect(dayState(day({ booked: 3, held: 1 }))).toBe("booked");
  });

  it("counts only booked functions against the limit", () => {
    expect(dayState(day({ limit: 2, held: 5 }))).toBe("hold");
    expect(dayState(day({ limit: 2, booked: 1 }))).toBe("limited");
    expect(dayState(day({ limit: 2, booked: 2 }))).toBe("full");
  });

  it("puts a closed date before everything else", () => {
    expect(dayState(day({ limit: 0, closed: true, booked: 1 }))).toBe("closed");
  });
});
