import { describe, expect, it } from "vitest";

import { DEFAULT_TEMPLATES, fillTemplate, firstName, templateFor } from "@/lib/message-templates";

describe("fillTemplate", () => {
  it("fills tags and drops lines whose tag is empty", () => {
    const text = fillTemplate(DEFAULT_TEMPLATES.booking_family, {
      name: "Priya",
      studio: "Lens Co",
      booking: "Wedding",
      functions: "- Haldi: 12 Feb",
      total: "₹1,000",
      received: null,
      balance: "₹1,000",
    });
    expect(text).toContain("Hello Priya,");
    expect(text).toContain("Total: ₹1,000");
    expect(text).not.toContain("Received");
    expect(text).not.toContain("{");
  });

  it("keeps unknown tags as typed", () => {
    expect(fillTemplate("Hi {nickname}", {})).toBe("Hi {nickname}");
  });

  it("uses the studio's wording when saved, ours otherwise", () => {
    expect(templateFor({ gallery_view: "Look: {link}" }, "gallery_view")).toBe("Look: {link}");
    expect(templateFor({}, "gallery_view")).toBe(DEFAULT_TEMPLATES.gallery_view);
    expect(firstName("  Priya  Sharma ")).toBe("Priya");
  });
});
