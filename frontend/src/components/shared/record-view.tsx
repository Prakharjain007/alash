import { LayoutGrid, List } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export type RecordView = "cards" | "list";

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
      className="border-line bg-surface-sunken inline-flex gap-0.5 rounded-xl border p-1"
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
}: {
  label: string;
  view: RecordView;
  children: ReactNode;
  /** Wider cards (about 28rem minimum) for records with many details, such as leads. */
  wide?: boolean;
}) {
  return (
    <ul
      aria-label={label}
      data-view={view}
      className={cn(
        "group/records",
        view === "cards"
          ? cn(
              "[&>li]:border-line [&>li]:bg-surface [&>li]:shadow-card grid gap-4 [&>li]:rounded-2xl [&>li]:border [&>li]:p-4 sm:[&>li]:p-5",
              wide
                ? "grid-cols-[repeat(auto-fill,minmax(min(100%,28rem),1fr))]"
                : "grid-cols-[repeat(auto-fit,minmax(min(100%,20rem),1fr))]",
            )
          : "border-line bg-surface divide-line shadow-card divide-y rounded-2xl border [&>li]:px-4 [&>li]:py-4 sm:[&>li]:px-5",
      )}
    >
      {children}
    </ul>
  );
}
