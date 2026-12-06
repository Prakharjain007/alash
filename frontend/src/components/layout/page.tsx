import { ChevronLeft, type LucideIcon } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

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

/** Title row: optional back link, h1, short description, meta line, and the page's actions (primary last). */
export function PageHeader({
  title,
  description,
  actions,
  back,
  meta,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  back?: { href: string; label: string };
  meta?: ReactNode;
}) {
  return (
    <header className="border-line space-y-3 border-b pb-4">
      {back ? (
        <Link
          href={back.href}
          className="text-ink-soft hover:text-ink -ml-1 inline-flex min-h-11 items-center gap-1 rounded-md px-1 text-sm md:min-h-8"
        >
          <ChevronLeft className="size-4" aria-hidden />
          {back.label}
        </Link>
      ) : null}
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div className="min-w-0 space-y-1">
          <h1 className="text-ink text-title font-semibold text-balance wrap-anywhere">{title}</h1>
          {description ? <p className="text-ink-soft max-w-prose text-sm">{description}</p> : null}
          {meta ? (
            <div className="text-ink-soft flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">{meta}</div>
          ) : null}
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
    </header>
  );
}

/** A titled group of related content on a page. Use h2 headings; actions sit on the right. */
export function Section({
  icon: Icon,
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
  /** Optional short context label above the title, sentence case ("This week", "Up next"). */
  eyebrow?: ReactNode;
  title?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  id?: string;
}) {
  return (
    <section
      id={id}
      aria-labelledby={id && title ? `${id}-title` : undefined}
      className={cn("space-y-4", className)}
    >
      {title || actions ? (
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex min-w-0 items-start gap-3">
            {Icon ? (
              <span
                aria-hidden
                className="text-ink-soft mt-0.5 flex size-6 shrink-0 items-center justify-center"
              >
                <Icon className="size-4.5" />
              </span>
            ) : null}
            <div className="min-w-0">
              {eyebrow ? (
                <p className="text-champagne-deep text-caption mb-0.5 font-medium">{eyebrow}</p>
              ) : null}
              {title ? (
                <h2 id={id ? `${id}-title` : undefined} className="text-ink text-section font-semibold">
                  {title}
                </h2>
              ) : null}
              {description ? <p className="text-ink-soft mt-0.5 max-w-prose text-sm">{description}</p> : null}
            </div>
          </div>
          {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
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
        "bg-surface border-line shadow-card rounded-xl border",
        flush ? "overflow-hidden" : "p-4 sm:p-5",
        className,
      )}
    >
      {children}
    </div>
  );
}
