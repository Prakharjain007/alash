import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { InfoTip } from "./info-tip";
import { ProgressMeter } from "./progress-meter";
import { TONE_TILE, type Tone } from "./tone";

/**
 * Key figures (money, counts) as large numbers.
 * - variant "cards" (default): one card per figure with a big Inter number; at most one
 *   `featured` (oxblood gradient) per group, for the figure the page is about. Optional `icon` tile.
 * - variant "strip": one card divided into cells, for 4+ closely related figures that read as a set.
 * `tone` colours the figure for status (success/warning/danger); `accent` picks the icon tile's topic
 * colour (gold for money, peacock for photos) when the figure carries no status.
 */
type StatTone = "default" | "danger" | "success" | "warning";

/** Hover help for figures that appear on many pages; a card's own `help` wins. */
const HELP: Record<string, string> = {
  Total: "The agreed price for the booking, after discount and add-ons.",
  Received: "Payments you have recorded or confirmed so far.",
  "Balance due": "What the family still has to pay: total minus received.",
  Balance: "What is still to be paid: total minus received.",
  "Still owed": "Money families still owe you across all bookings.",
  Overdue: "Instalments whose due date has passed and are not paid yet.",
  "Booked value": "The total of all booked weddings in this period.",
  Spent: "Expenses you recorded in this period.",
  Net: "Received minus spent in this period.",
  Earned: "Payments received in this period.",
  Queries: "Enquiries with tentative dates. They never block crew; they only warn.",
  Booked: "Confirmed weddings: dates are fixed and clash checks apply.",
  Selected: "Photos the family picked for the album.",
  Important: "Photos the family marked as must-have.",
  "Marked remove":
    "Photos the family asked you to leave out. Their web copies are deleted when selection closes.",
  "With comments": "Photos the family left a note on.",
};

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
  accent = "brand",
  featured = false,
  progress,
  help,
}: {
  label: string;
  /** Hover help for the label; common labels have one built in. Pass null for none. */
  help?: ReactNode | null;
  value: ReactNode;
  hint?: ReactNode;
  icon?: LucideIcon;
  tone?: StatTone;
  /** Topic colour of the icon tile when `tone` is default. */
  accent?: Tone;
  featured?: boolean;
  /** 0–100: a thin bar under the figure (e.g. share of the total received). Keep the % in `hint`. */
  progress?: { value: number; label: string };
}) {
  const tile: Tone = tone === "default" ? accent : tone;
  const tip = help === undefined ? HELP[label] : help;
  return (
    <div
      data-featured={featured || undefined}
      className={cn(
        "relative min-w-0 px-5 py-4 group-data-[variant=cards]/stats:@container",
        "group-data-[variant=cards]/stats:border-line group-data-[variant=cards]/stats:bg-surface group-data-[variant=cards]/stats:shadow-card group-data-[variant=cards]/stats:overflow-hidden group-data-[variant=cards]/stats:rounded-2xl group-data-[variant=cards]/stats:border group-data-[variant=cards]/stats:p-4 sm:group-data-[variant=cards]/stats:p-5",
        featured &&
          "group-data-[variant=cards]/stats:bg-oxblood group-data-[variant=cards]/stats:border-oxblood group-data-[variant=cards]/stats:shadow-raised",
      )}
    >
      {featured ? (
        // A soft rani glow in the corner of the featured card: depth, not decoration of the figure.
        <span
          aria-hidden
          className="glow-rani pointer-events-none absolute -top-10 -right-10 size-32 rounded-full"
        />
      ) : null}
      <div className="relative flex items-start justify-between gap-3">
        <dt
          className={cn(
            "flex items-center gap-1 text-sm font-medium",
            featured ? "text-champagne-light" : "text-ink-soft",
          )}
        >
          {label}
          {tip ? (
            <InfoTip
              label={`About ${label}`}
              className={featured ? "text-champagne-light/80 hover:text-paper" : undefined}
            >
              {tip}
            </InfoTip>
          ) : null}
        </dt>
        {Icon ? (
          <span
            aria-hidden
            className={cn(
              // Hidden on phones, where two cards share a row and the label needs the width.
              "hidden size-9 shrink-0 items-center justify-center rounded-xl sm:flex",
              featured ? "text-champagne bg-white/10 ring-1 ring-white/15" : TONE_TILE[tile],
            )}
          >
            <Icon className="size-4" />
          </span>
        ) : null}
      </div>
      <dd
        className={cn(
          "relative mt-3 leading-none font-semibold lining-nums tabular-nums",
          // Plain stat rows keep Inter; cards set the figure in Playfair, sized to the card's width
          // (two cards share a row on phones), so long amounts shrink rather than break mid-number.
          "font-sans text-2xl tracking-tight wrap-anywhere sm:text-3xl",
          "group-data-[variant=cards]/stats:font-figure group-data-[variant=cards]/stats:text-figure group-data-[variant=cards]/stats:tracking-normal group-data-[variant=cards]/stats:whitespace-nowrap",
          featured && "text-paper",
          !featured && tone === "default" && "text-ink",
          !featured && tone === "danger" && "text-danger",
          !featured && tone === "success" && "text-success",
          !featured && tone === "warning" && "text-warning",
        )}
      >
        {value}
      </dd>
      {progress ? (
        <dd className="relative mt-3">
          <ProgressMeter
            value={progress.value}
            label={progress.label}
            tone={tone === "default" ? accent : tone}
            onDark={featured}
          />
        </dd>
      ) : null}
      {hint ? (
        <dd className={cn("text-caption relative mt-2", featured ? "text-paper/80" : "text-ink-muted")}>
          {hint}
        </dd>
      ) : null}
    </div>
  );
}
