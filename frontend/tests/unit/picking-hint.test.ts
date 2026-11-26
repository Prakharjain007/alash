import { describe, expect, it } from "vitest";

import { pickingHint } from "@/features/gallery/client/picking-hint";

describe("pickingHint", () => {
  it("puts the package limit in context", () => {
    expect(pickingHint(80)).toContain("Your package allows 80 photos");
  });
  it("gives the usual album range when there is no limit", () => {
    expect(pickingHint(null)).toContain("60 to 120");
    expect(pickingHint(undefined)).toContain("60 to 120");
  });
});
