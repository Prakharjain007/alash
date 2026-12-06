import Link from "next/link";
import type { ReactNode } from "react";

import { CTA } from "@/features/marketing/site";
import { cn } from "@/lib/utils";


/** Sand pill button classes for marketing calls to action (one primary per view). */
export const ctaPrimary =
  "press-motion bg-site-accent text-canvas hover:bg-site-accent-hover inline-flex h-12 items-center justify-center gap-2 rounded-lg px-6 text-sm font-semibold transition-colors";
/** Glass pill for the secondary action next to it. */
export const ctaSecondary =
  "press-motion border-fg/25 text-fg hover:bg-fg/[0.06] inline-flex border h-12 items-center justify-center gap-2 rounded-lg px-6 text-sm font-medium transition-colors";

/** A small sentence-case pill that names a section (never all caps). */
export function SectionLabel({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={cn(
        "border-fg/15 text-fg-soft inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium",
        className,
      )}
    >
      <span aria-hidden className="bg-site-accent size-1.5 rounded-full" />
      {children}
    </span>
  );
}

/** Marketing gutters and width on the canvas background, with consistent spacing. */
export function MarketingSection({
  id,
  label,
  title,
  lede,
  children,
  align = "start",
  tone = "canvas",
  width = "page",
  className,
  srTitle,
}: {
  id?: string;
  label?: string;
  title?: ReactNode;
  /** Names a section that has no visible title (rendered as a visually hidden h2). */
  srTitle?: string;
  lede?: ReactNode;
  children?: ReactNode;
  align?: "start" | "center";
  tone?: "canvas" | "raised";
  width?: "page" | "detail" | "form";
  className?: string;
}) {
  const titleId = id ? `${id}-title` : undefined;
  return (
    <section
      id={id}
      aria-labelledby={title || srTitle ? titleId : undefined}
      className={cn(
        "relative isolate scroll-mt-24 overflow-x-clip py-14 lg:py-20",
        tone === "raised" ? "bg-canvas-raised" : "bg-canvas",
        className,
      )}
    >
      <div
        className={cn(
          "mx-auto px-4 sm:px-6 lg:px-10",
          { page: "max-w-page", detail: "max-w-detail", form: "max-w-form" }[width],
        )}
      >
        {!title && srTitle ? (
          <h2 id={titleId} className="sr-only">
            {srTitle}
          </h2>
        ) : null}
        {title ? (
          <div className={cn("max-w-2xl", align === "center" && "mx-auto text-center")}>
            {label ? <SectionLabel className="mb-5">{label}</SectionLabel> : null}
            <h2
              id={titleId}
              className="text-fg text-4xl leading-[1.05] font-semibold text-balance sm:text-5xl lg:text-6xl"
            >
              {title}
            </h2>
            {lede ? (
              <p className="text-fg-soft mt-5 text-base leading-7 text-pretty sm:text-lg sm:leading-8">
                {lede}
              </p>
            ) : null}
          </div>
        ) : null}
        {children ? <div className={title ? "mt-8 lg:mt-12" : undefined}>{children}</div> : null}
      </div>
    </section>
  );
}

/** The top of every marketing page: the one h1, a lede, the trial CTA and optional secondary action. */
export function PageHero({
  label,
  title,
  lede,
  secondary,
  children,
  align = "center",
  className,
}: {
  label?: string;
  title: ReactNode;
  lede: ReactNode;
  /** Optional glass button next to the trial button. */
  secondary?: { href: string; label: string };
  children?: ReactNode;
  align?: "start" | "center";
  className?: string;
}) {
  return (
    <section
      aria-labelledby="page-title"
      className={cn("tone-dark relative isolate overflow-x-clip pt-28 pb-12 lg:pt-32 lg:pb-16", className)}
    >
      <div
        className={cn(
          "max-w-page mx-auto px-4 sm:px-6 lg:px-10",
          align === "center" && "flex flex-col items-center text-center",
        )}
      >
        {label ? <SectionLabel className="mb-6">{label}</SectionLabel> : null}
        <h1
          id="page-title"
          className="text-fg max-w-4xl text-5xl leading-[1.02] font-semibold text-balance sm:text-6xl lg:text-7xl"
        >
          {title}
        </h1>
        <p className="text-fg-soft mt-6 max-w-2xl text-base leading-7 text-pretty sm:text-lg sm:leading-8">
          {lede}
        </p>
        <div className="mt-9 flex flex-wrap items-center gap-3">
          <Link href={CTA.trial.href} className={ctaPrimary}>
            {CTA.trial.label}
          </Link>
          {secondary ? (
            <Link href={secondary.href} className={ctaSecondary}>
              {secondary.label}
            </Link>
          ) : null}
        </div>
      </div>
      {children ? <div className="mt-16 lg:mt-24">{children}</div> : null}
    </section>
  );
}
