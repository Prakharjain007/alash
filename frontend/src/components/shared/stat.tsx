import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * Key figures (money, counts) as large numbers.
 * - variant "cards" (default): one card per figure with a big Cormorant number; at most one
 *   `featured` (oxblood) per group, for the figure the page is about. Optional `icon` tile.
 * - variant "strip": one card divided into cells, for 4+ closely related figures that read as a set.
 */
/** Icon tile colours: brand blush by default, the status colour when the figure carries one. */
const TONE_TILE = {
  default: "bg-champagne-subtle text-burgundy",
  danger: "bg-danger-subtle text-danger",
  success: "bg-success-subtle text-success",
  warning: "bg-warning-subtle text-warning",
} as const;

const COLUMNS = { 2: "sm:grid-cols-2", 3: "sm:grid-cols-3", 4: "sm:grid-cols-2 lg:grid-cols-4" } as const;

export function StatGroup({
  children,
  className,
  columns,
  variant = "cards",
}: {
  children: ReactNode;
  className?: string;
  columns?: keyof typeof COLUMNS;
  variant?: "strip" | "cards";
}) {
  return (
    <dl
      data-variant={variant}
      className={cn(
        "group/stats grid grid-cols-2",
        variant === "strip" &&
          "bg-surface border-line divide-line shadow-card divide-x divide-y rounded-2xl border",
        variant === "cards" && "gap-3 sm:gap-4",
        columns
          ? COLUMNS[columns]
          : variant === "strip"
            ? "sm:divide-y-0 lg:auto-cols-fr lg:grid-flow-col"
            : "lg:auto-cols-fr lg:grid-flow-col",
        className,
      )}
    >
      {children}
    </dl>
  );
}

export function Stat({
  label,
  value,
  hint,
  icon: Icon,
  tone = "default",
  featured = false,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon?: LucideIcon;
  tone?: "default" | "danger" | "success" | "warning";
  featured?: boolean;
}) {
  return (
    <div
      className={cn(
        "relative min-w-0 px-5 py-4",
        "group-data-[variant=cards]/stats:border-line group-data-[variant=cards]/stats:bg-surface group-data-[variant=cards]/stats:shadow-card group-data-[variant=cards]/stats:rounded-2xl group-data-[variant=cards]/stats:border group-data-[variant=cards]/stats:p-4 sm:group-data-[variant=cards]/stats:p-5",
        featured &&
          "group-data-[variant=cards]/stats:bg-oxblood group-data-[variant=cards]/stats:border-oxblood",
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <dt className={cn("text-sm font-medium", featured ? "text-paper/80" : "text-ink-soft")}>{label}</dt>
        {Icon ? (
          <span
            aria-hidden
            className={cn(
              // Hidden on phones, where two cards share a row and the label needs the width.
              "hidden size-9 shrink-0 items-center justify-center rounded-xl sm:flex",
              featured ? "text-champagne bg-white/10" : TONE_TILE[tone],
            )}
          >
            <Icon className="size-4" />
          </span>
        ) : null}
      </div>
      <dd
        className={cn(
          "font-display mt-3 text-3xl leading-none font-semibold tracking-tight",
          "group-data-[variant=cards]/stats:text-figure",
          featured && "text-paper",
          !featured && tone === "default" && "text-ink",
          !featured && tone === "danger" && "text-danger",
          !featured && tone === "success" && "text-success",
          !featured && tone === "warning" && "text-warning",
        )}
      >
        {value}
      </dd>
      {hint ? (
        <dd className={cn("text-caption mt-2", featured ? "text-paper/70" : "text-ink-muted")}>{hint}</dd>
      ) : null}
    </div>
  );
}
