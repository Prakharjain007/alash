"use client";

import { AlertTriangle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { S } from "@/features/studio-data";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

/** Toggle chips for picking crew or team members. */
export function PeoplePicker({
  label,
  people,
  selected,
  onChange,
  emptyText,
}: {
  label: string;
  people: { id: string; name: string; detail?: string | null }[];
  selected: string[];
  onChange: (ids: string[]) => void;
  emptyText: string;
}) {
  const chosen = new Set(selected);
  return (
    <fieldset>
      <legend className="text-ink mb-1.5 text-sm font-medium">{label}</legend>
      {people.length === 0 ? (
        <p className="text-ink-soft text-sm">{emptyText}</p>
      ) : (
        <div className="flex flex-wrap gap-1.5">
          {people.map((person) => {
            const on = chosen.has(person.id);
            return (
              <button
                key={person.id}
                type="button"
                aria-pressed={on}
                onClick={() =>
                  onChange(on ? selected.filter((id) => id !== person.id) : [...selected, person.id])
                }
                className={cn(
                  "rounded-full border px-3 py-1 text-sm transition-colors",
                  on
                    ? "border-oxblood bg-oxblood text-paper"
                    : "border-line bg-surface text-ink hover:border-ink-soft",
                )}
              >
                {person.name}
                {person.detail ? (
                  <span className={cn("ml-1", on ? "text-paper/70" : "text-ink-soft")}>{person.detail}</span>
                ) : null}
              </button>
            );
          })}
        </div>
      )}
    </fieldset>
  );
}

function describe(clash: S["Clash"]): string {
  const where = `${clash.other_order_title} (${clash.other_function_name})`;
  if (clash.type === "crew") return `${clash.crew_member_name} is already booked for ${where}.`;
  if (clash.type === "staff") return `${clash.staff_name ?? "A team member"} is already on ${where}.`;
  return `${where} is on the same day.`;
}

/** Clashes are warnings: the studio can still book (PRD D: warn before double-booking). */
export function ClashList({ clashes, className }: { clashes: S["Clash"][]; className?: string }) {
  if (clashes.length === 0) return null;
  const people = clashes.filter((c) => c.type !== "date");
  const dates = clashes.filter((c) => c.type === "date");
  return (
    <div
      role="status"
      className={cn("border-warning/30 bg-warning-subtle rounded-lg border px-3 py-2 text-sm", className)}
    >
      <p className="text-warning flex items-center gap-1.5 font-medium">
        <AlertTriangle className="size-4" aria-hidden />
        {people.length > 0 ? "Double-booked" : "Another booking that day"}
      </p>
      <ul className="text-ink mt-1 space-y-0.5">
        {[...people, ...dates].map((clash, i) => (
          <li
            key={`${clash.type}-${clash.other_order_id}-${clash.crew_member_id ?? clash.staff_membership_id ?? i}`}
          >
            {formatDate(clash.event_date)}: {describe(clash)}
          </li>
        ))}
      </ul>
    </div>
  );
}

const STATUS_LABEL: Record<S["OrderStatus"], string> = {
  quoted: "Quotation sent",
  confirmed: "Confirmed",
  completed: "Completed",
  cancelled: "Cancelled",
};

const STATUS_VARIANT: Record<S["OrderStatus"], "success" | "neutral" | "danger" | "info"> = {
  quoted: "info",
  confirmed: "success",
  completed: "neutral",
  cancelled: "danger",
};

export function StatusBadge({ status }: { status: S["OrderStatus"] }) {
  return <Badge variant={STATUS_VARIANT[status]}>{STATUS_LABEL[status]}</Badge>;
}
