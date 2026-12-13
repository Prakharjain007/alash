"use client";

import { LayoutGrid, List } from "lucide-react";
import { useSyncExternalStore, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export type RecordView = "cards" | "list";

// Phones always get cards: a list row squeezed to 375px reads worse than a card (2026-12-11).
const WIDE = "(min-width: 48rem)";
function subscribe(change: () => void) {
  const query = window.matchMedia(WIDE);
  query.addEventListener("change", change);
  return () => query.removeEventListener("change", change);
}

/** True on tablets and up, where the list view is offered. False on phones and on the server. */
export function useListAllowed() {
  return useSyncExternalStore(
    subscribe,
    () => window.matchMedia(WIDE).matches,
    () => false,
  );
}

export function ViewToggle({
  label,
  view,
  onChange,
}: {
  label: string;
  view: RecordView;
  onChange: (view: RecordView) => void;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="border-line bg-surface-sunken hidden gap-0.5 rounded-xl border p-1 md:inline-flex"
    >
      <Button
        type="button"
        size="sm"
        className="min-h-11 sm:min-h-9"
        variant={view === "cards" ? "default" : "ghost"}
        aria-pressed={view === "cards"}
        onClick={() => onChange("cards")}
      >
        <LayoutGrid aria-hidden="true" />
        Cards
      </Button>
      <Button
        type="button"
        size="sm"
        className="min-h-11 sm:min-h-9"
        variant={view === "list" ? "default" : "ghost"}
        aria-pressed={view === "list"}
        onClick={() => onChange("list")}
      >
        <List aria-hidden="true" />
        List
      </Button>
    </div>
  );
}

export function RecordList({
  label,
  view,
  children,
  wide = false,
  columns,
}: {
  label: string;
  view: RecordView;
  children: ReactNode;
  /** Wider cards (about 28rem minimum) for records with many details, such as leads. */
  wide?: boolean;
  /**
   * Column headings for the list view on wide screens, with the grid template the rows use, e.g.
   * `{ labels: ["Client", "Bookings", "Contact"], grid: "md:grid-cols-[1fr_1fr_1.5fr]" }`.
   */
  columns?: { labels: string[]; grid: string };
}) {
  const listAllowed = useListAllowed();
  view = listAllowed ? view : "cards";
  return (
    <ul
      aria-label={label}
      data-view={view}
      className={cn(
        "group/records",
        view === "cards"
          ? cn(
              // Each card: a rani-to-gold hairline along the top, and a lift on hover (2026-12-13).
              "[&>li]:border-line [&>li]:bg-surface [&>li]:shadow-card [&>li]:hover-lift grid gap-4 [&>li]:relative [&>li]:overflow-hidden [&>li]:rounded-2xl [&>li]:border [&>li]:p-4 sm:[&>li]:p-5",
              "[&>li]:before:absolute [&>li]:before:inset-x-0 [&>li]:before:top-0 [&>li]:before:h-0.5 [&>li]:before:bg-(image:--rule-gradient) [&>li]:before:content-['']",
              wide
                ? "grid-cols-[repeat(auto-fill,minmax(min(100%,28rem),1fr))]"
                : "grid-cols-[repeat(auto-fit,minmax(min(100%,20rem),1fr))]",
            )
          : "border-line bg-surface divide-line shadow-card divide-y rounded-2xl border [&>li]:px-4 [&>li]:py-4 sm:[&>li]:px-5",
      )}
    >
      {view === "list" && columns ? (
        <li
          aria-hidden
          className={cn(
            "bg-surface-sunken text-ink-soft hidden gap-3 rounded-t-2xl !py-2.5 text-xs font-semibold md:grid",
            columns.grid,
          )}
        >
          {columns.labels.map((label) => (
            <span key={label}>{label}</span>
          ))}
        </li>
      ) : null}
      {children}
    </ul>
  );
}
