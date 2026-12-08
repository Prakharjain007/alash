import type { CSSProperties } from "react";

import type { S } from "@/features/studio-data";

/**
 * Guest page looks on the client: the palette maths (a mirror of backend `guest_brand/look.py`, so
 * the settings preview matches what guests see without a round trip) and how a look becomes CSS
 * variables on the guest pages. Both sides are tested against the same examples.
 */

export type GuestLook = S["GuestLook"];
export type GuestPalette = S["GuestPalette"];
export type PageLook = S["GuestPageLook"];
export type WebFontFace = S["WebFont"];

export const WHITE = "#ffffff";
export const NEAR_BLACK = "#1d1a18";
const MIN_CONTRAST = 4.5;
const LIGHT_PAGE: Record<string, string> = { neutral: "#fcfcfb", warm: "#fbf6ee" };
const DARK_PAGE: Record<string, string> = { neutral: "#141416", warm: "#1b1512" };
const DARK_BASE = "#121012";
const LIGHT_INK = "#f7f3ee";
/** Text on the cover scrim; the scrim is always dark (the page colour of a dark look, else near-black). */
export const ON_SCRIM = "#fffaf5";
export const MIN_OVERLAY = 20;
export const MAX_OVERLAY = 85;

// --- colour maths (Python's colorsys and round-half-even, so results match the server exactly) ---

type Rgb = [number, number, number];

const rgb = (hex: string): Rgb => {
  const h = hex.replace("#", "");
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255) as Rgb;
};

function roundHalfEven(x: number): number {
  const r = Math.round(x);
  return Math.abs(x % 1) === 0.5 ? 2 * Math.round(x / 2) : r;
}

const hex = (c: Rgb) =>
  "#" +
  c
    .map((v) =>
      roundHalfEven(Math.max(0, Math.min(1, v)) * 255)
        .toString(16)
        .padStart(2, "0"),
    )
    .join("");

const mod1 = (x: number) => ((x % 1) + 1) % 1;

function toHls([r, g, b]: Rgb): Rgb {
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const l = (max + min) / 2;
  if (max === min) return [0, l, 0];
  const range = max - min;
  const s = l <= 0.5 ? range / (max + min) : range / (2 - max - min);
  const rc = (max - r) / range;
  const gc = (max - g) / range;
  const bc = (max - b) / range;
  const h = r === max ? bc - gc : g === max ? 2 + rc - bc : 4 + gc - rc;
  return [mod1(h / 6), l, s];
}

function fromHls(h: number, l: number, s: number): Rgb {
  if (s === 0) return [l, l, l];
  const m2 = l <= 0.5 ? l * (1 + s) : l + s - l * s;
  const m1 = 2 * l - m2;
  const v = (hue: number) => {
    const x = mod1(hue);
    if (x < 1 / 6) return m1 + (m2 - m1) * x * 6;
    if (x < 0.5) return m2;
    if (x < 2 / 3) return m1 + (m2 - m1) * (2 / 3 - x) * 6;
    return m1;
  };
  return [v(h + 1 / 3), v(h), v(h - 1 / 3)];
}

/** a moved t of the way to b. */
export function mix(a: string, b: string, t: number): string {
  const [ra, rb] = [rgb(a), rgb(b)];
  return hex(ra.map((x, i) => x + (rb[i] - x) * t) as Rgb);
}

export function luminance(colour: string): number {
  const channel = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  const [r, g, b] = rgb(colour).map(channel);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

/**
 * The least scrim strength (%) at which ON_SCRIM text still reads at 4.5:1 over a pure white photo.
 * CSS color-mix in srgb blends the same way as mix(), so this is the worst case the page can show.
 * A near-black scrim needs about 56%; a tinted one a little more. Never above 100.
 */
export function scrimFloor(scrim: string): number {
  for (let strength = 0; strength <= 100; strength += 1)
    if (contrast(ON_SCRIM, mix("#ffffff", scrim, strength / 100)) >= MIN_CONTRAST) return strength;
  return 100;
}

/** fg, darker or lighter (same hue) until it reads on every background at `ratio`. */
export function readable(fg: string, backgrounds: string[], ratio = MIN_CONTRAST): string {
  if (backgrounds.every((bg) => contrast(fg, bg) >= ratio)) return fg;
  const darker = backgrounds.every((bg) => luminance(bg) > 0.18);
  const [h, l0, s] = toHls(rgb(fg));
  const step = darker ? -0.02 : 0.02;
  let light = l0;
  while (light >= 0 && light <= 1) {
    light += step;
    const candidate = hex(fromHls(h, Math.max(0, Math.min(1, light)), s));
    if (backgrounds.every((bg) => contrast(candidate, bg) >= ratio)) return candidate;
  }
  return darker ? NEAR_BLACK : WHITE;
}

export const isHex = (v: string) => /^#[0-9a-fA-F]{6}$/.test(v);

// --- palette ------------------------------------------------------------------------------------

export function pageColour(look: GuestLook): string {
  const accent = look.accent.toLowerCase();
  if (look.tone === "custom" && look.background) return look.background.toLowerCase();
  if (look.mode === "dark")
    return look.tone === "tinted"
      ? mix(DARK_BASE, accent, 0.16)
      : (DARK_PAGE[look.tone] ?? DARK_PAGE.neutral);
  return look.tone === "tinted" ? mix(WHITE, accent, 0.06) : (LIGHT_PAGE[look.tone] ?? LIGHT_PAGE.neutral);
}

export const isDark = (bg: string) => luminance(bg) <= 0.18;

function onColour(fill: string): string {
  const best = contrast("#fffaf5", fill) >= contrast(NEAR_BLACK, fill) ? "#fffaf5" : NEAR_BLACK;
  return readable(best, [fill]);
}

export function palette(look: GuestLook): GuestPalette {
  const accent = look.accent.toLowerCase();
  const bg = pageColour(look);
  const dark = isDark(bg);
  const surface = mix(bg, WHITE, dark ? 0.06 : 0.7);
  const tint = mix(bg, accent, dark ? 0.16 : 0.09);
  const line = dark ? mix(bg, WHITE, 0.16) : mix(bg, accent, 0.22);
  const ink = readable(dark ? mix(LIGHT_INK, accent, 0.06) : mix(NEAR_BLACK, accent, 0.1), [
    bg,
    surface,
    tint,
  ]);
  const soft = readable(mix(ink, bg, 0.32), [bg, surface, tint]);
  const fill = readable(accent, [bg], 3);
  return {
    bg,
    surface,
    ink,
    soft,
    accent: fill,
    accent_text: readable(accent, [bg, surface, tint]),
    on_accent: onColour(fill),
    tint,
    line,
    scrim: dark ? bg : mix(NEAR_BLACK, accent, 0.15),
  };
}

/** In plain words, what was changed so text stays readable (the server says the same). */
export function contrastNotes(look: GuestLook, p: GuestPalette): string[] {
  const accent = look.accent.toLowerCase();
  const way = (c: string) => (luminance(c) < luminance(accent) ? "darker" : "lighter");
  const notes: string[] = [];
  if (p.accent_text !== accent)
    notes.push(
      `Text in your accent colour is shown ${way(p.accent_text)} (${p.accent_text}) so it reads at 4.5:1 on the page.`,
    );
  if (p.accent !== accent)
    notes.push(`Buttons use a ${way(p.accent)} accent (${p.accent}) so they stand out from the page.`);
  if (look.tone === "custom" && look.background && isDark(p.bg) !== (look.mode === "dark"))
    notes.push(
      `Your page colour is ${isDark(p.bg) ? "dark" : "light"}, so the text is ${isDark(p.bg) ? "light" : "dark"}.`,
    );
  return notes;
}

// --- fonts --------------------------------------------------------------------------------------

const KIND: Record<string, "serif" | "sans" | "script"> = {
  inter: "sans",
  manrope: "sans",
  jost: "sans",
  cormorant: "serif",
  playfair: "serif",
  marcellus: "serif",
  cinzel: "serif",
  dm_serif: "serif",
  great_vibes: "script",
};
const FALLBACK = {
  serif: 'Georgia, "Times New Roman", serif',
  sans: "ui-sans-serif, system-ui, sans-serif",
  script: "cursive",
};

/** The CSS font-family for a font id: the app's own Inter and Cormorant, else a bundled face. */
export function fontStack(id: string): string {
  const fallback = FALLBACK[KIND[id] ?? "sans"];
  if (id === "inter") return `var(--font-inter), ${fallback}`;
  if (id === "cormorant") return `var(--font-cormorant), ${fallback}`;
  return `"gb-${id.replace(/[^a-z_]/g, "")}", ${fallback}`;
}

/** Font names and URLs come from our own API; quotes and brackets are stripped all the same. */
const safe = (v: string) => v.replace(/["()\\;{}<>]/g, "");

export function fontFaceCss(faces: WebFontFace[]): string {
  return faces
    .filter((f) => f.url.startsWith("/api/"))
    .map(
      (f) =>
        `@font-face{font-family:"${safe(f.family)}";font-weight:${Number(f.weight) || 400};font-style:normal;font-display:swap;src:url("${safe(f.url)}") format("woff2");}`,
    )
    .join("");
}

// --- shape --------------------------------------------------------------------------------------

/** Card, photo and button radii for each corner style. */
export const CORNERS = {
  square: { card: "0.25rem", photo: "0", button: "0.25rem" },
  soft: { card: "1rem", photo: "0.375rem", button: "0.5rem" },
  round: { card: "1.5rem", photo: "0.875rem", button: "0.875rem" },
} as const;

type Shape = Pick<PageLook, "corners" | "buttons" | "heading_font" | "body_font">;

/** Every CSS variable a guest page reads, from a palette and a shape. */
export function lookVars(p: GuestPalette, shape: Shape, overlay = 45): CSSProperties {
  const r = CORNERS[shape.corners] ?? CORNERS.soft;
  const o = Math.max(MIN_OVERLAY, Math.min(MAX_OVERLAY, overlay));
  return {
    "--g-bg": p.bg,
    "--g-surface": p.surface,
    "--g-ink": p.ink,
    "--g-soft": p.soft,
    "--g-accent": p.accent,
    "--g-accent-text": p.accent_text,
    "--g-on-accent": p.on_accent,
    "--g-tint": p.tint,
    "--g-line": p.line,
    "--g-scrim": p.scrim,
    "--g-on-scrim": ON_SCRIM,
    "--g-overlay": `${o}%`,
    // where the title sits the scrim is never lighter than this look needs for light text at 4.5:1 over white
    "--g-overlay-strong": `${Math.max(o, scrimFloor(p.scrim))}%`,
    "--g-overlay-soft": `${Math.round(o * 0.6)}%`,
    "--g-heading": fontStack(shape.heading_font),
    // a script face is for the big title only; section headings use the body face
    "--g-heading-2": fontStack(KIND[shape.heading_font] === "script" ? shape.body_font : shape.heading_font),
    "--g-body": fontStack(shape.body_font),
    "--g-radius": r.card,
    "--g-photo-radius": r.photo,
    "--g-button-radius": shape.buttons === "pill" ? "999px" : r.button,
  } as CSSProperties;
}

/** Events with no saved look keep their gallery theme's colours; this is the shape they get. */
export const LEGACY_SHAPE = {
  "--g-heading": fontStack("cormorant"),
  "--g-heading-2": fontStack("cormorant"),
  "--g-body": fontStack("inter"),
  "--g-radius": CORNERS.soft.card,
  "--g-photo-radius": CORNERS.soft.photo,
  "--g-button-radius": CORNERS.soft.button,
  "--g-on-scrim": ON_SCRIM,
} as CSSProperties;

/** A look the studio is editing, as the page would receive it (for the live preview). */
export function previewLook(
  look: GuestLook,
  extra: { cover_url: string | null; logo_url: string | null; fonts: WebFontFace[] },
): PageLook {
  return {
    template: look.template,
    mode: isDark(pageColour(look)) ? "dark" : "light",
    corners: look.corners,
    grid: look.grid,
    buttons: look.buttons,
    hero: look.hero,
    cover_fit: look.cover_fit,
    focal_x: look.focal_x,
    focal_y: look.focal_y,
    overlay: look.overlay,
    display_name: look.display_name ?? null,
    event_title: look.event_title ?? null,
    welcome: look.welcome ?? null,
    cover_url: extra.cover_url,
    cover_small_url: extra.cover_url,
    logo_url: extra.logo_url,
    palette: palette(look),
    heading_font: look.heading_font,
    body_font: look.body_font,
    fonts: extra.fonts,
  };
}

/** A template's look, keeping the studio's words (name, title, welcome) and its cover framing. */
export function applyTemplate(current: GuestLook, template: { look: GuestLook }): GuestLook {
  return {
    ...template.look,
    display_name: current.display_name,
    event_title: current.event_title,
    welcome: current.welcome,
    focal_x: current.focal_x,
    focal_y: current.focal_y,
    cover_fit: current.cover_fit,
  };
}
