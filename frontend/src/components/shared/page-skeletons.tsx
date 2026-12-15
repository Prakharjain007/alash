import type { ReactNode } from "react";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

/**
 * Route loading skeletons (2026-12-15): each signed-in route's `loading.tsx` is built from these
 * blocks in the shape of its own page, so nothing jumps when the content arrives. Every block is the
 * same `skeleton-sweep` (surface-sunken base, light sweep, still under reduced motion) on the usual card
 * chrome; titles that are known before the data are rendered for real.
 */

/** The page frame: width, a polite "Loading" status, and the blocks. Pages inside a layout that already
 * draws the frame (billing tabs, settings) use `LoadingBody` instead. */
export function LoadingPage({
  width,
  className,
  children,
}: {
  width?: "page" | "detail" | "form";
  className?: string;
  children: ReactNode;
}) {
  return (
    <PageContainer width={width} className={className}>
      <LoadingBody>{children}</LoadingBody>
    </PageContainer>
  );
}

export function LoadingBody({ children }: { children: ReactNode }) {
  return (
    <>
      <p className="sr-only" role="status">
        Loading page
      </p>
      {children}
    </>
  );
}

/** Buttons in a header or toolbar: outline-sized blocks, the primary one last. */
export function ActionsSkeleton({ count = 1, className }: { count?: number; className?: string }) {
  return (
    <div aria-hidden className={cn("flex flex-wrap items-center gap-2", className)}>
      {Array.from({ length: count }, (_, i) => (
        <Skeleton
          key={i}
          className={cn("h-10 rounded-lg", i === count - 1 ? "w-32" : "hidden w-28 sm:block")}
        />
      ))}
    </div>
  );
}

/**
 * The page header. With a `title` it is the real PageHeader (the title is known before the data),
 * with skeleton actions; without one, the title itself is a bar (a record's name).
 */
export function HeaderSkeleton({
  title,
  description,
  back,
  eyebrow = false,
  meta = false,
  actions = 0,
}: {
  title?: string;
  description?: string;
  back?: { href: string; label: string };
  /** Show a bar for a data-driven eyebrow (today's date). */
  eyebrow?: boolean;
  /** Show a line of badges under the title (status, number). */
  meta?: boolean;
  actions?: number;
}) {
  return (
    <PageHeader
      title={title ?? <InlineBar className="h-9 w-64 max-w-full sm:h-10" />}
      description={description}
      back={back}
      eyebrow={eyebrow ? <InlineBar className="h-4 w-40" /> : undefined}
      meta={meta ? <MetaSkeleton /> : undefined}
      actions={actions > 0 ? <ActionsSkeleton count={actions} /> : undefined}
    />
  );
}

/** A skeleton bar that may sit inside a heading or paragraph (PageHeader's h1 and eyebrow `<p>`). */
function InlineBar({ className }: { className?: string }) {
  return (
    <span
      data-slot="skeleton"
      aria-hidden
      className={cn("skeleton-sweep inline-block rounded-md align-middle", className)}
    />
  );
}

function MetaSkeleton() {
  return (
    <div aria-hidden className="flex flex-wrap items-center gap-2 pt-1">
      <Skeleton className="h-6 w-20 rounded-full" />
      <Skeleton className="h-6 w-24 rounded-full" />
      <Skeleton className="h-4 w-28" />
    </div>
  );
}

/** The filter bar above a record list: search and a few selects in a bordered strip. */
export function ToolbarSkeleton({ filters = 2 }: { filters?: number }) {
  return (
    <div
      aria-hidden
      className="border-line bg-surface flex flex-wrap items-center gap-2 rounded-xl border p-3"
    >
      <Skeleton className="h-10 w-full rounded-lg sm:max-w-xs" />
      {Array.from({ length: filters }, (_, i) => (
        <Skeleton key={i} className="h-10 w-44 rounded-lg" />
      ))}
    </div>
  );
}

/** A row of filter chips (galleries, leads), optionally with a search box on the right. */
export function ChipsSkeleton({ count = 5, search = false }: { count?: number; search?: boolean }) {
  return (
    <div aria-hidden className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex flex-wrap gap-1.5">
        {Array.from({ length: count }, (_, i) => (
          <Skeleton key={i} className={cn("h-9 rounded-full", i === 0 ? "w-16" : "w-24")} />
        ))}
      </div>
      {search ? <Skeleton className="h-10 w-full rounded-lg sm:w-64" /> : null}
    </div>
  );
}

/**
 * Tabs: `line` is the SubNav under a header, `pill` a TabsList (segmented), `prominent` the booking's
 * section bar.
 */
export function TabsSkeleton({
  count = 4,
  variant = "line",
}: {
  count?: number;
  variant?: "line" | "pill" | "prominent";
}) {
  const items = Array.from({ length: count }, (_, i) => i);
  if (variant === "prominent")
    return (
      <div
        aria-hidden
        className="bg-surface border-line shadow-card flex flex-wrap gap-1 rounded-2xl border p-1.5"
      >
        {items.map((i) => (
          <Skeleton key={i} className={cn("h-11 rounded-xl", i === 0 ? "w-28" : "w-24")} />
        ))}
      </div>
    );
  if (variant === "pill")
    return (
      <div
        aria-hidden
        className="bg-surface ring-line inline-flex max-w-full flex-wrap gap-1 rounded-lg p-[3px] ring-1 ring-inset"
      >
        {items.map((i) => (
          <div key={i} className="flex min-h-11 w-20 items-center justify-center rounded-md md:min-h-8">
            <Skeleton className="h-3.5 w-12" />
          </div>
        ))}
      </div>
    );
  return (
    <div aria-hidden className="border-line -mx-4 flex flex-wrap gap-x-1 border-b px-4 sm:mx-0 sm:px-0">
      {items.map((i) => (
        <div key={i} className="flex min-h-11 items-center px-3">
          <Skeleton className={cn("h-3.5", i === 0 ? "w-16" : "w-20")} />
        </div>
      ))}
    </div>
  );
}

/** A StatGroup "strip": figures side by side in one card (bookings totals). */
export function StripStatsSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div
      aria-hidden
      className="bg-surface border-line divide-line shadow-card grid grid-cols-2 divide-x divide-y rounded-2xl border sm:divide-y-0 lg:auto-cols-fr lg:grid-flow-col"
    >
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="space-y-2.5 px-5 py-4">
          <Skeleton className="h-3.5 w-20" />
          <Skeleton className="h-7 w-24" />
        </div>
      ))}
    </div>
  );
}

/** A Section heading: icon tile, title and a line, with an action on the right. `band` keeps the
 * band's card height (the oxblood band itself arrives with the content). */
export function SectionHeadingSkeleton({
  band = false,
  action = false,
  description = true,
}: {
  band?: boolean;
  action?: boolean;
  description?: boolean;
}) {
  return (
    <div
      aria-hidden
      className={cn(
        "flex flex-wrap items-center justify-between gap-3",
        band && "bg-surface border-line shadow-card rounded-2xl border px-4 py-4 sm:px-5",
      )}
    >
      <div className="flex min-w-0 items-center gap-3">
        <Skeleton className="size-9 shrink-0 rounded-xl" />
        <div className="space-y-2">
          <Skeleton className="h-6 w-40" />
          {description ? <Skeleton className="h-3.5 w-56 max-w-full opacity-70" /> : null}
        </div>
      </div>
      {action ? <Skeleton className="h-10 w-32 rounded-lg" /> : null}
    </div>
  );
}

/** A table in a flush Panel: header row, then rows with a two-line first cell and figures; the
 * extra columns fold away on phones like the real tables' secondary columns. */
export function TableSkeleton({ rows = 5, columns = 4 }: { rows?: number; columns?: number }) {
  const rest = Array.from({ length: Math.max(0, columns - 1) }, (_, i) => i);
  return (
    <div
      className="skeleton-delay bg-surface border-line shadow-card overflow-hidden rounded-2xl border"
      aria-busy="true"
      aria-label="Loading"
    >
      <div className="border-line flex items-center gap-6 border-b px-5 py-3">
        <Skeleton className="h-3 flex-[2] opacity-70" />
        {rest.map((i) => (
          <Skeleton key={i} className={cn("h-3 flex-1 opacity-70", i > 0 && "hidden md:block")} />
        ))}
      </div>
      <div className="divide-line divide-y">
        {Array.from({ length: rows }, (_, r) => (
          <div key={r} className="flex items-center gap-6 px-5 py-3.5">
            <div className="min-w-0 flex-[2] space-y-2">
              <Skeleton className="h-3.5 w-3/5" />
              <Skeleton className="h-3 w-2/5 opacity-70" />
            </div>
            {rest.map((i) => (
              <Skeleton key={i} className={cn("h-3.5 flex-1", i > 0 && "hidden md:block")} />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

function FieldSkeleton({ wide = true }: { wide?: boolean }) {
  return (
    <div className="space-y-2">
      <Skeleton className="h-3.5 w-24" />
      <Skeleton className={cn("h-10 rounded-lg", wide ? "w-full" : "w-1/2")} />
    </div>
  );
}

/** FormSection cards (title and help on the left, fields on the right), then the submit row.
 * `sections` lists how many fields each card holds. */
export function FormSkeleton({
  sections = [3, 2],
  submit = true,
}: {
  sections?: number[];
  submit?: boolean;
}) {
  return (
    <div aria-hidden className="skeleton-delay space-y-4">
      {sections.map((fields, s) => (
        <div
          key={s}
          className="bg-surface border-line shadow-card grid gap-5 rounded-2xl border p-5 sm:p-6 md:grid-cols-[13rem_minmax(0,1fr)] md:gap-8"
        >
          <div className="space-y-2">
            <Skeleton className="h-4 w-32" />
            <Skeleton className="h-3 w-44 max-w-full opacity-70" />
          </div>
          <div className="space-y-4">
            {Array.from({ length: fields }, (_, f) => (
              <FieldSkeleton key={f} wide={f % 3 !== 2} />
            ))}
          </div>
        </div>
      ))}
      {submit ? (
        <div className="flex justify-end gap-2 pt-2">
          <Skeleton className="h-10 w-24 rounded-lg" />
          <Skeleton className="h-10 w-32 rounded-lg" />
        </div>
      ) : null}
    </div>
  );
}

/** A settings Section: heading, then a Panel of fields or of switch rows. */
export function PanelSectionSkeleton({
  fields = 3,
  rows,
  action = false,
}: {
  fields?: number;
  /** Switch/setting rows (label, line, control) instead of fields. */
  rows?: number;
  action?: boolean;
}) {
  return (
    <div aria-hidden className="skeleton-delay space-y-4">
      <SectionHeadingSkeleton action={action} />
      <div className="bg-surface border-line shadow-card rounded-2xl border p-4 sm:p-5">
        {rows ? (
          <div className="divide-line -my-1 divide-y">
            {Array.from({ length: rows }, (_, i) => (
              <div key={i} className="flex items-center justify-between gap-4 py-3">
                <div className="min-w-0 flex-1 space-y-2">
                  <Skeleton className="h-3.5 w-2/5" />
                  <Skeleton className="h-3 w-3/5 opacity-70" />
                </div>
                <Skeleton className="h-6 w-11 shrink-0 rounded-full" />
              </div>
            ))}
          </div>
        ) : (
          <div className="space-y-4">
            {Array.from({ length: fields }, (_, f) => (
              <FieldSkeleton key={f} wide={f % 3 !== 2} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

/** Link rows grouped under small headings (the settings home): icon tile, title, summary, chevron. */
export function LinkGroupsSkeleton({ groups = [4, 3, 3] }: { groups?: number[] }) {
  return (
    <div aria-hidden className="skeleton-delay space-y-section">
      {groups.map((rows, g) => (
        <div key={g} className="space-y-2">
          <Skeleton className="h-4 w-20" />
          <div className="bg-surface border-line shadow-card divide-line divide-y overflow-hidden rounded-2xl border">
            {Array.from({ length: rows }, (_, i) => (
              <div key={i} className="flex items-center gap-3 px-5 py-3.5 sm:px-6">
                <Skeleton className="size-9 shrink-0 rounded-lg" />
                <div className="min-w-0 flex-1 space-y-2">
                  <Skeleton className="h-3.5 w-40 max-w-full" />
                  <Skeleton className="h-3 w-64 max-w-full opacity-70" />
                </div>
                <Skeleton className="size-4 shrink-0 rounded-sm" />
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

/** Cards that each hold a heading and a short list (deliverable stages, crew schedule days). */
export function ListCardsSkeleton({ cards = 3, rows = 3 }: { cards?: number; rows?: number }) {
  return (
    <div aria-hidden className="skeleton-delay space-y-4">
      {Array.from({ length: cards }, (_, c) => (
        <div key={c} className="bg-surface border-line shadow-card space-y-3 rounded-2xl border p-4 sm:p-5">
          <div className="flex items-center justify-between gap-3">
            <Skeleton className="h-5 w-40" />
            <Skeleton className="h-6 w-16 rounded-full" />
          </div>
          {Array.from({ length: rows }, (_, r) => (
            <div key={r} className="flex items-center gap-3">
              <Skeleton className="size-8 shrink-0 rounded-full" />
              <Skeleton className="h-3.5 flex-1" />
              <Skeleton className="hidden h-3.5 w-24 sm:block" />
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

/** Record cards in the RecordList grid (bookings, clients, leads): a name, a badge, two facts. */
export function RecordCardsSkeleton({ count = 6, wide = false }: { count?: number; wide?: boolean }) {
  return (
    <div
      className={cn(
        "skeleton-delay grid gap-4",
        wide
          ? "grid-cols-[repeat(auto-fill,minmax(min(100%,28rem),1fr))]"
          : "grid-cols-[repeat(auto-fit,minmax(min(100%,20rem),1fr))]",
      )}
      aria-busy="true"
      aria-label="Loading"
    >
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="bg-surface border-line shadow-card space-y-4 rounded-2xl border p-4 sm:p-5">
          <div className="flex items-start justify-between gap-3">
            <Skeleton className="h-5 w-3/5" />
            <Skeleton className="h-6 w-20 rounded-full" />
          </div>
          <div className="space-y-2">
            <Skeleton className="h-3.5 w-2/5" />
            <Skeleton className="h-3.5 w-1/2 opacity-70" />
          </div>
          <div className="border-line flex items-center justify-between border-t pt-3">
            <Skeleton className="h-3.5 w-24" />
            <Skeleton className="h-3.5 w-16" />
          </div>
        </div>
      ))}
    </div>
  );
}

/** A plain card of lines (a side panel, a summary card). */
export function CardSkeleton({ lines = 3, className }: { lines?: number; className?: string }) {
  return (
    <div
      aria-hidden
      className={cn(
        "skeleton-delay bg-surface border-line shadow-card space-y-3 rounded-2xl border p-4 sm:p-5",
        className,
      )}
    >
      <Skeleton className="h-5 w-36" />
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton key={i} className={cn("h-3.5", i % 2 ? "w-3/5 opacity-70" : "w-4/5")} />
      ))}
    </div>
  );
}

/** Two columns: a main list and a side stack of small cards (today, client detail). */
export function SplitSkeleton({ main, side }: { main: ReactNode; side: ReactNode }) {
  return (
    <div className="gap-section grid lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <div className="min-w-0 space-y-4">{main}</div>
      <div className="min-w-0 space-y-4">{side}</div>
    </div>
  );
}

/** The calendar: month title and controls, layer chips, then the month grid beside the day panel on
 * wide screens; phones get the list of days. */
export function CalendarSkeleton() {
  return (
    <div aria-hidden className="skeleton-delay space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Skeleton className="h-7 w-44" />
        <div className="flex items-center gap-2">
          <Skeleton className="hidden h-9 w-20 rounded-lg md:block" />
          <Skeleton className="size-10 rounded-lg" />
          <Skeleton className="size-10 rounded-lg" />
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <Skeleton className="mr-1 h-3.5 w-10" />
        {Array.from({ length: 4 }, (_, i) => (
          <Skeleton key={i} className="h-7 w-24 rounded-full" />
        ))}
      </div>
      <div className="grid min-w-0 gap-4 min-[900px]:grid-cols-[minmax(0,1fr)_minmax(18.5rem,42%)] xl:grid-cols-[minmax(0,1fr)_minmax(19rem,24rem)]">
        <div className="min-w-0">
          <div className="bg-surface border-line shadow-card hidden overflow-hidden rounded-2xl border md:block">
            <div className="bg-line grid grid-cols-7 gap-px">
              {Array.from({ length: 7 }, (_, i) => (
                <div key={`h${i}`} className="bg-surface px-2 py-2.5">
                  <Skeleton className="h-3.5 w-8" />
                </div>
              ))}
              {Array.from({ length: 35 }, (_, i) => (
                <div key={i} className="bg-surface h-32 space-y-2 p-1.5 xl:h-36">
                  <Skeleton className="size-6 rounded-full" />
                  {i % 5 === 1 || i % 7 === 4 ? <Skeleton className="h-5 w-full rounded-md" /> : null}
                </div>
              ))}
            </div>
          </div>
          <div className="md:hidden">
            <ListCardsSkeleton cards={3} rows={2} />
          </div>
        </div>
        <CardSkeleton lines={5} className="hidden self-start min-[900px]:block" />
      </div>
    </div>
  );
}

function StatCardSkeleton() {
  return (
    <div className="bg-surface border-line shadow-card space-y-4 rounded-2xl border p-4 sm:p-5">
      <div className="flex items-center justify-between">
        <Skeleton className="h-3.5 w-24" />
        <Skeleton className="hidden size-9 rounded-xl sm:block" />
      </div>
      <Skeleton className="h-9 w-28" />
      <Skeleton className="h-3 w-20 opacity-70" />
    </div>
  );
}

/** The booking page: hero card (back link, name, badges, actions, four facts), the film strip, the
 * payment band with its figures, the section tabs and the Functions band with function cards. */
export function BookingSkeleton() {
  return (
    <div aria-hidden className="skeleton-delay space-y-section">
      <div className="space-y-6">
        <div className="bg-hero border-line shadow-card relative space-y-3 overflow-hidden rounded-2xl border p-5 sm:p-7">
          <span className="rule-accent absolute inset-x-0 top-0 h-[3px]" />
          <Skeleton className="h-5 w-24" />
          <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
            <div className="min-w-0 space-y-2">
              <Skeleton className="h-9 w-72 max-w-full sm:h-10" />
              <MetaSkeleton />
            </div>
            <ActionsSkeleton count={3} />
          </div>
          <div className="border-line/70 mt-5 grid grid-cols-1 gap-x-6 gap-y-4 border-t pt-5 sm:grid-cols-2 lg:grid-cols-4">
            {Array.from({ length: 4 }, (_, i) => (
              <div key={i} className="space-y-2">
                <Skeleton className="h-3 w-16 opacity-70" />
                <Skeleton className={i === 0 ? "h-5 w-40" : "h-4 w-32"} />
              </div>
            ))}
          </div>
        </div>
        <Skeleton className="h-24 w-full rounded-md" />
      </div>
      <div className="space-y-4">
        <SectionHeadingSkeleton band action description={false} />
        <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
          {Array.from({ length: 4 }, (_, i) => (
            <StatCardSkeleton key={i} />
          ))}
        </div>
      </div>
      <TabsSkeleton variant="prominent" count={6} />
      <div className="space-y-4">
        <SectionHeadingSkeleton band action />
        <div className="grid gap-4 md:grid-cols-2">
          {Array.from({ length: 2 }, (_, i) => (
            <div
              key={i}
              className="bg-surface border-line shadow-card flex gap-4 rounded-2xl border p-4 sm:p-5"
            >
              <Skeleton className="h-20 w-16 shrink-0 rounded-xl" />
              <div className="min-w-0 flex-1 space-y-2.5">
                <Skeleton className="h-5 w-2/5" />
                <Skeleton className="h-3.5 w-3/5 opacity-70" />
                <div className="flex gap-2 pt-1">
                  <Skeleton className="h-7 w-20 rounded-full" />
                  <Skeleton className="h-7 w-24 rounded-full" />
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
