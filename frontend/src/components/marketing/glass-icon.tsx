import type { LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

/* Server-safe (no client behaviour), so Server Components can pass a Lucide icon to it. */

const TONES = { accent: "text-site-accent", steel: "text-fg-soft", fg: "text-fg" } as const;

export type GlassTone = keyof typeof TONES;

/** A hairline icon tile: a thin border, a quiet fill and a line icon. No gloss, no glow. */
export function GlassIcon({
  icon: Icon,
  tone = "accent",
  className,
}: {
  icon: LucideIcon;
  tone?: GlassTone;
  className?: string;
}) {
  return (
    <span
      aria-hidden
      className={cn(
        "border-fg/15 bg-fg/[0.04] grid size-12 shrink-0 place-items-center rounded-xl border",
        TONES[tone],
        className,
      )}
    >
      <Icon className="size-[42%]" strokeWidth={1.6} />
    </span>
  );
}
