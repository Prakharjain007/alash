import { describe, expect, it } from "vitest";

import { sameSitePath } from "@/features/auth/use-after-sign-in";

describe("sameSitePath", () => {
  it("keeps paths on this site", () => {
    expect(sameSitePath("/invite/abc?x=1#top")).toBe("/invite/abc?x=1#top");
    expect(sameSitePath("/dashboard")).toBe("/dashboard");
  });

  it("refuses anything that would leave the app", () => {
    for (const next of [
      null,
      "",
      "https://evil.example",
      "//evil.example",
      "/\\evil.example",
      "/\\/evil.example",
      "\\\\evil.example",
      "javascript:alert(1)",
    ]) {
      expect(sameSitePath(next)).toBeNull();
    }
  });
});
