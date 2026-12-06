import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api/errors";

export function EmptyState({
  title,
  body,
  action,
  icon: Icon,
}: {
  title: string;
  body: string;
  action?: ReactNode;
  /** Optional lucide icon shown in a blush tile above the title. */
  icon?: LucideIcon;
}) {
  return (
    <div className="border-line-strong bg-surface rounded-2xl border border-dashed px-6 py-12 text-center">
      {Icon ? (
        <span
          aria-hidden
          className="bg-champagne-subtle text-burgundy mx-auto mb-3 flex size-11 items-center justify-center rounded-xl"
        >
          <Icon className="size-5" />
        </span>
      ) : null}
      <p className="text-ink font-semibold">{title}</p>
      <p className="text-ink-soft mx-auto mt-1 max-w-md text-sm">{body}</p>
      {action ? <div className="mt-4 flex justify-center">{action}</div> : null}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message = error instanceof ApiError ? error.message : "Something went wrong while loading this page.";
  return (
    <div role="alert" className="border-danger/25 bg-danger-subtle rounded-2xl border px-5 py-4">
      <p className="text-danger font-medium">Couldn&apos;t load this</p>
      <p className="text-ink-soft mt-1 text-sm">{message}</p>
      {onRetry ? (
        <Button variant="outline" size="sm" className="mt-3" onClick={onRetry}>
          Try again
        </Button>
      ) : null}
    </div>
  );
}

export function RowsSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-2" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-11 w-full" />
      ))}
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
