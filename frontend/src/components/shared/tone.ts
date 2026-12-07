/**
 * Accent tones for icon tiles, empty states and progress (DESIGN_SYSTEM.md, Accent tones).
 * One tone per topic so areas read apart at a glance:
 * brand (rani) = weddings and bookings · gold = money · peacock = photos, sharing, guest AI ·
 * info = people and notices · success / warning / danger = status only.
 */
export type Tone = "brand" | "gold" | "peacock" | "info" | "success" | "warning" | "danger";

/** Icon tile: a soft wash of the tone with its strong colour for the icon (every pair ≥ 4.5:1). */
export const TONE_TILE: Record<Tone, string> = {
  brand: "bg-gradient-to-br from-rani-subtle to-champagne-subtle text-rani-deep ring-1 ring-rani/15",
  gold: "bg-gradient-to-br from-champagne-wash to-surface text-champagne-deep ring-1 ring-champagne/30",
  peacock: "bg-gradient-to-br from-peacock-subtle to-surface text-peacock ring-1 ring-peacock/15",
  info: "bg-gradient-to-br from-info-subtle to-surface text-info ring-1 ring-info/15",
  success: "bg-gradient-to-br from-success-subtle to-surface text-success ring-1 ring-success/15",
  warning: "bg-gradient-to-br from-warning-subtle to-surface text-warning ring-1 ring-warning/20",
  danger: "bg-gradient-to-br from-danger-subtle to-surface text-danger ring-1 ring-danger/15",
};

/** Progress fill per tone; brand uses the rani gradient. */
export const TONE_BAR: Record<Tone, string> = {
  brand: "bg-(image:--progress-gradient)",
  gold: "bg-champagne-deep",
  peacock: "bg-peacock",
  info: "bg-info",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
};
