import { describe, expect, it } from "vitest";

import {
  applyTemplate,
  contrast,
  contrastNotes,
  fontFaceCss,
  fontStack,
  lookVars,
  mix,
  ON_SCRIM,
  palette,
  previewLook,
  scrimFloor,
  type GuestLook,
  type GuestPalette,
} from "@/features/guest-brand/look";

// Made by the server's guest_brand/look.py: the preview must draw exactly what guests will get.
import server from "./fixtures/guest-looks.json";

type Case = { look: GuestLook; palette: GuestPalette; notes?: string[] };
const cases = server as Record<string, Case>;

function readable(p: GuestPalette) {
  for (const text of [p.ink, p.soft])
    for (const bg of [p.bg, p.surface, p.tint]) expect(contrast(text, bg)).toBeGreaterThanOrEqual(4.5);
  expect(contrast(p.accent_text, p.bg)).toBeGreaterThanOrEqual(4.5);
  expect(contrast(p.on_accent, p.accent)).toBeGreaterThanOrEqual(4.5);
  expect(contrast(p.accent, p.bg)).toBeGreaterThanOrEqual(3);
}

describe("guest page palette", () => {
  it.each(Object.entries(cases))("%s matches the server and reads at 4.5:1", (_, c) => {
    const p = palette(c.look);
    expect(p).toEqual(c.palette);
    readable(p);
    if (c.notes) expect(contrastNotes(c.look, p)).toEqual(c.notes);
  });

  it("darkens a pale accent and says so", () => {
    const look = cases.pale.look;
    const p = palette(look);
    expect(p.accent_text).not.toBe(look.accent);
    expect(contrastNotes(look, p).join(" ")).toMatch(/darker .* 4\.5:1/);
  });

  it("has nothing to say about a template that already reads well", () => {
    expect(contrastNotes(cases.classic_ivory.look, palette(cases.classic_ivory.look))).toEqual([]);
  });
});

describe("templates", () => {
  it("apply every style but keep the studio's words and cover framing", () => {
    const mine: GuestLook = {
      ...cases.classic_ivory.look,
      display_name: "Lens & Light",
      welcome: "Thank you for coming",
      event_title: "Aanya & Kabir",
      focal_x: 20,
      focal_y: 80,
    };
    const next = applyTemplate(mine, cases.midnight_gold);
    expect(next).toMatchObject({
      template: "midnight_gold",
      mode: "dark",
      heading_font: "playfair",
      grid: "masonry",
      display_name: "Lens & Light",
      welcome: "Thank you for coming",
      event_title: "Aanya & Kabir",
      focal_x: 20,
      focal_y: 80,
    });
  });

  it("become the CSS variables the guest page reads", () => {
    const look = cases.floral_blush.look;
    const vars = lookVars(palette(look), look, 10) as Record<string, string>;
    expect(vars["--g-bg"]).toBe(cases.floral_blush.palette.bg);
    expect(vars["--g-button-radius"]).toBe("999px"); // pill buttons
    expect(vars["--g-overlay"]).toBe("20%"); // never under the minimum
    // and strong enough where the title sits for 4.5:1 over a white photo
    expect(vars["--g-overlay-strong"]).toBe(`${scrimFloor(palette(look).scrim)}%`);
    expect(vars["--g-heading"]).toContain('"gb-great_vibes"');
    expect(vars["--g-heading-2"]).toContain('"gb-jost"'); // script only for the big title
  });

  it("preview as the page would receive them", () => {
    const look = cases.royal_heritage.look;
    const page = previewLook(look, { cover_url: "blob:x", logo_url: null, fonts: [] });
    expect(page.mode).toBe("dark");
    expect(page.palette).toEqual(cases.royal_heritage.palette);
    expect(page.cover_small_url).toBe("blob:x");
  });
});

describe("fonts", () => {
  it("use the app's own Inter and Cormorant without a download", () => {
    expect(fontStack("inter")).toMatch(/^var\(--font-inter\)/);
    expect(fontStack("cormorant")).toMatch(/^var\(--font-cormorant\)/);
  });

  it("load bundled files from our own API only, with swap", () => {
    const css = fontFaceCss([
      {
        family: "gb-cinzel",
        weight: 500,
        style: "normal",
        url: "/api/v1/document-fonts/cinzel-latin-500-normal.woff2",
      },
      { family: "evil", weight: 400, style: "normal", url: "https://fonts.example.com/x.woff2" },
      { family: 'x"}body{', weight: 400, style: "normal", url: "/api/v1/document-fonts/a.woff2" },
    ]);
    expect(css).toContain("font-display:swap");
    expect(css).toContain("/api/v1/document-fonts/cinzel-latin-500-normal.woff2");
    expect(css).not.toContain("example.com");
    expect(css).not.toContain("}body{");
  });
});

describe("scrim floor", () => {
  it("is the least strength that keeps the title at 4.5:1 over white, for every template", () => {
    expect(scrimFloor("#000000")).toBe(55);
    for (const { look } of Object.values(cases)) {
      const scrim = palette(look).scrim;
      const floor = scrimFloor(scrim);
      expect(contrast(ON_SCRIM, mix("#ffffff", scrim, floor / 100))).toBeGreaterThanOrEqual(4.5);
      if (floor > 0) expect(contrast(ON_SCRIM, mix("#ffffff", scrim, (floor - 1) / 100))).toBeLessThan(4.5);
    }
  });
});
