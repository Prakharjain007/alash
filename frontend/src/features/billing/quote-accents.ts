/**
 * Accent colours a quotation PDF may print in, the same list as the server's QUOTE_ACCENTS.
 * The PDF is the studio's own document (like a gallery theme), so these sit outside the app's
 * design tokens on purpose (docs/design/DESIGN_DECISIONS.md). "brand" uses the studio's brand colour.
 */
export const QUOTE_ACCENTS = {
  espresso: { label: "Espresso", hex: "#292421" },
  oxblood: { label: "Oxblood", hex: "#351019" },
  burgundy: { label: "Burgundy", hex: "#713f49" },
  navy: { label: "Navy", hex: "#1f3a5f" },
  forest: { label: "Forest", hex: "#2f4f3a" },
  teal: { label: "Teal", hex: "#1d5c63" },
  gold: { label: "Antique gold", hex: "#7a6238" },
  charcoal: { label: "Charcoal", hex: "#3a3a3a" },
  brand: { label: "Your brand colour", hex: "#292421" },
} as const;

export type QuoteAccent = keyof typeof QUOTE_ACCENTS;
