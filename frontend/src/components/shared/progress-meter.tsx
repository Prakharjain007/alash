import { cn } from "@/lib/utils";

import { TONE_BAR, type Tone } from "./tone";

/**
 * A thin progress bar for how far something has got (paid of total, steps done, picks used).
 * Always pair it with the figure in text nearby: the bar is a glance, the words are the answer.
 */
export function ProgressMeter({
  value,
  label,
  tone = "brand",
  className,
  onDark = false,
}: {
  /** 0–100. */
  value: number;
  /** Accessible name, e.g. "Paid so far". */
  label: string;
  tone?: Tone;
  className?: string;
  /** On an oxblood fill: a translucent track and a gold bar. */
  onDark?: boolean;
}) {
  const pct = Math.max(0, Math.min(100, Math.round(value)));
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={pct}
      aria-valuetext={`${pct}%`}
      className={cn(
        "h-1.5 w-full overflow-hidden rounded-full",
        onDark ? "bg-white/15" : "bg-surface-sunken ring-line/60 ring-1 ring-inset",
        className,
      )}
    >
      <div
        className={cn(
          "h-full rounded-full transition-[width] duration-500 ease-(--ease-out-soft)",
          onDark ? "bg-champagne" : TONE_BAR[tone],
        )}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}
