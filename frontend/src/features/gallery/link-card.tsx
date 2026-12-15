"use client";

import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { CopyButton } from "@/components/shared/copy-button";
import { TONE_TILE, type Tone } from "@/components/shared/tone";
import { cn } from "@/lib/utils";

/**
 * A link the studio sends to someone, as a card: who it is for, the link itself, what goes with it
 * (PIN, event code), and its actions. Copy is the card's one gold action; WhatsApp and the rest
 * follow as outline or ghost buttons. A thin tone rule on top says which flow it belongs to:
 * rani for album selection, peacock for Spotlight, gold for viewing.
 */
export function LinkCard({
  tone,
  icon: Icon,
  title,
  badge,
  description,
  link,
  copyLabel,
  details,
  actions,
  menu,
}: {
  tone: Tone;
  icon: LucideIcon;
  title: string;
  badge?: ReactNode;
  description: ReactNode;
  link: string;
  /** Accessible name of the copy button, e.g. "Copy the couple's album selection link". */
  copyLabel: string;
  /** What has to go with the link (PIN, album ID, event code). */
  details?: ReactNode;
  /** Buttons after Copy (WhatsApp, QR poster). */
  actions?: ReactNode;
  /** A RowActions menu in the corner. */
  menu?: ReactNode;
}) {
  return (
    <li
      className={cn(
        "border-line bg-surface shadow-card relative flex min-w-0 flex-col gap-3 overflow-hidden rounded-2xl border p-4 sm:p-5",
        "before:absolute before:inset-x-0 before:top-0 before:h-1",
        tone === "peacock"
          ? "before:bg-peacock"
          : tone === "gold"
            ? "before:bg-champagne"
            : "before:bg-(image:--progress-gradient)",
      )}
    >
      <div className="flex items-start gap-3">
        <span
          aria-hidden
          className={cn("flex size-11 shrink-0 items-center justify-center rounded-xl", TONE_TILE[tone])}
        >
          <Icon className="size-5" />
        </span>
        <div className="min-w-0 flex-1 space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-subsection text-ink font-semibold">{title}</h3>
            {badge}
          </div>
          <div className="text-ink-soft text-sm">{description}</div>
        </div>
        {menu ? <div className="-mt-1 -mr-2 shrink-0">{menu}</div> : null}
      </div>
      <p
        className="border-line bg-surface-sunken text-ink-soft truncate rounded-lg border px-3 py-2 font-mono text-xs"
        title={link}
      >
        {link.replace(/^https?:\/\//, "")}
      </p>
      {details ? <div className="text-ink-soft text-sm">{details}</div> : null}
      <div className="mt-auto flex flex-wrap gap-2 pt-1">
        <CopyButton variant="card" text={link} aria-label={copyLabel}>
          Copy link
        </CopyButton>
        {actions}
      </div>
    </li>
  );
}
