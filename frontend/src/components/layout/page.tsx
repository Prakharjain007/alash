import { ChevronLeft, Sparkles, type LucideIcon } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { TONE_TILE, type Tone } from "@/components/shared/tone";
import { buttonVariants } from "@/components/ui/button-variants";
import { assistantEntryHref, type AssistantEntry } from "@/features/assistant/entry";
import { cn } from "@/lib/utils";

/**
 * Page building blocks. Every signed-in page is: PageHeader → (optional SubNav) → Sections.
 * See docs/design/COMPONENT_CATALOG.md for when to use each.
 */

const WIDTHS = { page: "max-w-page", detail: "max-w-detail", form: "max-w-form" } as const;

/** Constrains a page's content width. Lists use "page", detail pages "detail", forms "form". */
export function PageContainer({
  width = "page",
  className,
  children,
}: {
  width?: keyof typeof WIDTHS;
  className?: string;
  children: ReactNode;
}) {
  return <div className={cn("space-y-section w-full", WIDTHS[width], className)}>{children}</div>;
}

/**
 * Title row: optional back link (the breadcrumb to the parent list), context eyebrow, h1, short
 * description, meta line, and the page's actions (primary last). A rani-to-gold hairline sits under it.
 */
export function PageHeader({
  title,
  description,
  actions,
  back,
  meta,
  eyebrow,
  plain = false,
  assistant,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  back?: { href: string; label: string };
  meta?: ReactNode;
  /** Short sentence-case context above the title ("Money", "Wedding booking"). */
  eyebrow?: ReactNode;
  /** No accent rule (when the header already sits inside a hero card). */
  plain?: boolean;
  assistant?: AssistantEntry;
}) {
  return (
    <header className={cn("relative space-y-3", !plain && "pb-5")}>
      {back ? (
        <Link
          href={back.href}
          className="text-ink-soft hover:text-rani-deep -ml-2 inline-flex min-h-11 items-center gap-1 rounded-full px-2 text-sm font-medium transition-colors md:min-h-8"
        >
          <ChevronLeft className="size-4" aria-hidden />
          {back.label}
        </Link>
      ) : null}
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div className="min-w-0 space-y-1">
          {eyebrow ? <p className="text-champagne-deep text-sm font-semibold">{eyebrow}</p> : null}
          <h1 className="text-ink sm:text-title text-3xl font-bold text-balance wrap-anywhere">{title}</h1>
          {description ? (
            <p className="text-ink-soft hidden max-w-prose text-sm sm:block">{description}</p>
          ) : null}
          {meta ? (
            <div className="text-ink-soft flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">{meta}</div>
          ) : null}
        </div>
        {actions || assistant ? (
          <div className="flex flex-wrap items-center gap-2">
            {assistant && (
              <Link
                href={assistantEntryHref(assistant)}
                className={buttonVariants({ variant: "outline", size: "sm" })}
              >
                <Sparkles aria-hidden className="size-4" />
                Ask Slate
              </Link>
            )}
            {actions}
          </div>
        ) : null}
      </div>
      {plain ? null : <span aria-hidden className="rule-accent absolute inset-x-0 bottom-0 h-px" />}
    </header>
  );
}

/**
 * A titled group of related content on a page. Use h2 headings; actions sit on the right.
 * `look` sets the heading apart so neighbouring sections read as different topics (2026-12-13):
 * - `plain` (default): icon tile, title and description on the workspace.
 * - `band`: the heading sits on an oxblood band with light text, a gold icon and a rani glow. Use it
 *   for the one or two sections a page is mostly about (at most two per page).
 * - `ruled`: an editorial heading over a rani-to-gold rule, for supporting sections.
 */
export function Section({
  icon: Icon,
  tone = "brand",
  look = "plain",
  eyebrow,
  title,
  description,
  actions,
  children,
  className,
  id,
}: {
  /** Icon tile beside the title, so sections are told apart at a glance. One icon per topic. */
  icon?: LucideIcon;
  /** Topic colour of the icon tile: brand (bookings), gold (money), peacock (photos), info (people). */
  tone?: Tone;
  look?: "plain" | "band" | "ruled";
  /** Optional short context label above the title, sentence case ("This week", "Up next"). */
  eyebrow?: ReactNode;
  title?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  id?: string;
}) {
  const band = look === "band";
  return (
    <section
      id={id}
      data-look={look}
      aria-labelledby={id && title ? `${id}-title` : undefined}
      className={cn("space-y-4", className)}
    >
      {title || actions ? (
        <div
          className={cn(
            "flex flex-wrap items-center justify-between gap-3",
            band &&
              "bg-oxblood shadow-raised relative overflow-hidden rounded-2xl px-4 py-4 sm:px-5 [&>:not(.glow-rani)]:relative",
            look === "ruled" && "relative items-end pb-3",
          )}
        >
          {band ? <span aria-hidden className="glow-rani absolute -top-10 -left-6 size-40" /> : null}
          <div className="flex min-w-0 items-center gap-3">
            {Icon ? (
              <span
                aria-hidden
                className={cn(
                  "flex size-9 shrink-0 items-center justify-center rounded-xl",
                  band ? "text-champagne bg-paper/10 ring-champagne/30 ring-1" : TONE_TILE[tone],
                )}
              >
                <Icon className="size-4.5" />
              </span>
            ) : null}
            <div className="min-w-0">
              {eyebrow ? (
                <p
                  className={cn(
                    "text-caption mb-0.5 font-semibold",
                    band ? "text-champagne-light" : "text-champagne-deep",
                  )}
                >
                  {eyebrow}
                </p>
              ) : null}
              {title ? (
                <h2
                  id={id ? `${id}-title` : undefined}
                  className={cn("text-section font-bold", band ? "text-paper" : "text-ink")}
                >
                  {title}
                </h2>
              ) : null}
              {description ? (
                <p
                  className={cn(
                    "mt-0.5 max-w-prose text-sm",
                    band ? "text-champagne-light" : "text-ink-soft",
                  )}
                >
                  {description}
                </p>
              ) : null}
            </div>
          </div>
          {actions ? (
            // On the band, actions sit on a light pill so ghost, outline and link buttons stay readable.
            <div
              className={cn(
                "flex flex-wrap items-center gap-2",
                band && "bg-surface text-ink shadow-card rounded-xl p-1",
              )}
            >
              {actions}
            </div>
          ) : null}
          {look === "ruled" ? (
            <span aria-hidden className="rule-accent absolute inset-x-0 bottom-0 h-px" />
          ) : null}
        </div>
      ) : null}
      {children}
    </section>
  );
}

/** White surface for tables, lists and forms. `flush` removes padding (tables, row lists). */
export function Panel({
  children,
  className,
  flush = false,
}: {
  children: ReactNode;
  className?: string;
  flush?: boolean;
}) {
  return (
    <div
      data-slot="panel"
      className={cn(
        "bg-surface border-line shadow-card rounded-2xl border",
        flush ? "overflow-hidden" : "p-4 sm:p-5",
        className,
      )}
    >
      {children}
    </div>
  );
}
