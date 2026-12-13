import { CircleAlert, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

import { TONE_TILE, type Tone } from "./tone";

/**
 * Nothing here yet: an invitation to act, never a blank. Say what will appear and give the one action
 * that makes it appear. A soft wash of the topic's tone keeps it from reading as an error.
 */
export function EmptyState({
  title,
  body,
  action,
  icon: Icon,
  tone = "brand",
  compact = false,
}: {
  title: string;
  body: string;
  action?: ReactNode;
  /** Optional lucide icon shown in a tone tile above the title. */
  icon?: LucideIcon;
  /** Topic colour of the icon tile and wash (brand, gold for money, peacock for photos). */
  tone?: Tone;
  /** Less padding, for empty sections inside a page rather than an empty page. */
  compact?: boolean;
}) {
  return (
    <div
      className={cn(
        "border-line bg-hero relative overflow-hidden rounded-2xl border border-dashed text-center",
        compact ? "px-5 py-8" : "px-6 py-12 sm:py-14",
      )}
    >
      {Icon ? (
        <span
          aria-hidden
          className={cn(
            "mx-auto mb-4 flex items-center justify-center rounded-2xl",
            compact ? "size-11" : "size-14",
            TONE_TILE[tone],
          )}
        >
          <Icon className={compact ? "size-5" : "size-6"} />
        </span>
      ) : null}
      <p className={cn("text-ink font-semibold", compact ? "text-subsection" : "text-base")}>{title}</p>
      <p className="text-ink-soft mx-auto mt-1 max-w-md text-sm text-balance">{body}</p>
      {action ? <div className="mt-5 flex flex-wrap justify-center gap-2">{action}</div> : null}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message = error instanceof ApiError ? error.message : "Something went wrong while loading this page.";
  return (
    <div
      role="alert"
      className="border-danger/25 bg-danger-subtle flex items-start gap-3 rounded-2xl border px-5 py-4"
    >
      <CircleAlert aria-hidden className="text-danger mt-0.5 size-5 shrink-0" />
      <div className="min-w-0">
        <p className="text-danger font-semibold">Couldn&apos;t load this</p>
        <p className="text-ink-soft mt-1 text-sm">{message}</p>
        {onRetry ? (
          <Button variant="outline" size="sm" className="mt-3" onClick={onRetry}>
            Try again
          </Button>
        ) : null}
      </div>
    </div>
  );
}

/** Loading rows of a list: the shape of an entry (avatar, two lines, a figure), not bare bars. */
export function RowsSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div
      // Inside a Panel it drops its own card chrome so cards never nest.
      className="skeleton-delay bg-surface border-line shadow-card divide-line divide-y overflow-hidden rounded-2xl border in-data-[slot=panel]:-mx-1 in-data-[slot=panel]:border-0 in-data-[slot=panel]:bg-transparent in-data-[slot=panel]:shadow-none"
      aria-busy="true"
      aria-label="Loading"
    >
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex items-center gap-4 px-5 py-3.5">
          <Skeleton className="size-9 shrink-0 rounded-full" />
          <div className="min-w-0 flex-1 space-y-2">
            <Skeleton className="h-3.5 w-2/5" />
            <Skeleton className="h-3 w-3/5 opacity-70" />
          </div>
          <Skeleton className="hidden h-6 w-20 rounded-full sm:block" />
        </div>
      ))}
    </div>
  );
}

/** Loading figures: the outline of a StatGroup's cards. */
export function StatsSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div
      className="skeleton-delay grid grid-cols-2 gap-3 sm:gap-4 lg:auto-cols-fr lg:grid-flow-col"
      aria-hidden
    >
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="bg-surface border-line shadow-card space-y-4 rounded-2xl border p-4 sm:p-5">
          <div className="flex items-center justify-between">
            <Skeleton className="h-3.5 w-24" />
            <Skeleton className="hidden size-9 rounded-xl sm:block" />
          </div>
          <Skeleton className="h-9 w-28" />
          <Skeleton className="h-3 w-20 opacity-70" />
        </div>
      ))}
    </div>
  );
}

/** Loading record cards (bookings, clients) in their grid. */
export function CardsSkeleton({ count = 6 }: { count?: number }) {
  return (
    <div
      className="skeleton-delay grid gap-4 sm:grid-cols-2 xl:grid-cols-3"
      aria-busy="true"
      aria-label="Loading"
    >
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="bg-surface border-line shadow-card space-y-4 rounded-2xl border p-5">
          <div className="flex items-start justify-between gap-3">
            <Skeleton className="h-6 w-3/5" />
            <Skeleton className="h-6 w-16 rounded-full" />
          </div>
          <Skeleton className="h-3.5 w-2/5" />
          <Skeleton className="h-12 w-full rounded-xl" />
        </div>
      ))}
    </div>
  );
}

/** Loading a record page (a booking): its header card, the date strip, the figures and a list. */
export function DetailSkeleton() {
  return (
    <div className="skeleton-delay space-y-section" aria-busy="true" aria-label="Loading">
      <div className="bg-surface border-line shadow-card space-y-5 rounded-2xl border p-5 sm:p-6">
        <Skeleton className="h-3.5 w-24" />
        <Skeleton className="h-9 w-2/3 max-w-md" />
        <div className="flex flex-wrap gap-2">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-9 w-28 rounded-lg" />
          ))}
        </div>
        <div className="border-line grid gap-4 border-t pt-5 sm:grid-cols-4">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="space-y-2">
              <Skeleton className="h-3 w-16 opacity-70" />
              <Skeleton className="h-4 w-32" />
            </div>
          ))}
        </div>
      </div>
      <Skeleton className="h-20 w-full rounded-xl" />
      <StatsSkeleton count={4} />
      <RowsSkeleton rows={3} />
    </div>
  );
}

export function FieldError({ message, id }: { message?: string; id?: string }) {
  if (!message) return null;
  return (
    <p id={id} className="text-danger mt-1 text-sm">
      {message}
    </p>
  );
}
