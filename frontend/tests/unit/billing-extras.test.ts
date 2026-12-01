import { describe, expect, it } from "vitest";

import { moveItem } from "@/features/billing/api";
import { pickedTerms } from "@/features/billing/quote-terms";
import { signatureFileError } from "@/features/billing/signature-upload";

describe("moveItem", () => {
  it("swaps with the neighbour and ignores moves past either end", () => {
    expect(moveItem(["a", "b", "c"], 1, -1)).toEqual(["b", "a", "c"]);
    expect(moveItem(["a", "b", "c"], 1, 1)).toEqual(["a", "c", "b"]);
    expect(moveItem(["a", "b"], 0, -1)).toEqual(["a", "b"]);
    expect(moveItem(["a", "b"], 1, 1)).toEqual(["a", "b"]);
  });
});

describe("pickedTerms", () => {
  const library = [
    { id: "1", title: "Cancellation", body: "No refunds.", position: 0 },
    { id: "2", title: "Travel", body: "Travel is extra.", position: 1 },
  ];
  it("keeps the quotation's order and drops terms deleted from the library", () => {
    expect(pickedTerms(["2", "gone", "1"], library).map((t) => t.title)).toEqual(["Travel", "Cancellation"]);
  });
  it("is empty when the letterhead's terms are used", () => {
    expect(pickedTerms(null, library)).toEqual([]);
  });
});

describe("signatureFileError", () => {
  it("accepts small PNG and JPG images only", () => {
    expect(signatureFileError({ type: "image/png", size: 50_000 })).toBeNull();
    expect(signatureFileError({ type: "image/jpeg", size: 50_000 })).toBeNull();
    expect(signatureFileError({ type: "image/webp", size: 50_000 })).toMatch(/PNG or JPG/);
    expect(signatureFileError({ type: "image/png", size: 2_000_000 })).toMatch(/1 MB/);
  });
});
