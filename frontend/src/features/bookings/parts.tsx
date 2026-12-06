"use client";

import { AlertTriangle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { S } from "@/features/studio-data";
import { formatDate, formatDisplayName } from "@/lib/format";
import { cn } from "@/lib/utils";

/**
 * Toggle chips for picking crew or team members. `busy` (person id → where they are) marks people
 * already on another booking that day, before anyone picks them; picking them is still allowed.
 */
export function PeoplePicker({
  label,
  people,
  selected,
  onChange,
  emptyText,
  busy,
}: {
  label: string;
  people: { id: string; name: string; detail?: string | null }[];
  selected: string[];
  onChange: (ids: string[]) => void;
  emptyText: string;
  busy?: Map<string, string>;
}) {
  const chosen = new Set(selected);
  const busyHere = people.filter((p) => busy?.has(p.id));
  return (
    <fieldset>
      <legend className="text-ink mb-1.5 text-sm font-medium">{label}</legend>
      {people.length === 0 ? (
        <p className="text-ink-soft text-sm">{emptyText}</p>
      ) : (
        <div className="flex flex-wrap gap-1.5">
          {people.map((person) => {
            const on = chosen.has(person.id);
            const elsewhere = busy?.get(person.id);
            return (
              <button
                key={person.id}
                type="button"
                aria-pressed={on}
                title={elsewhere ? `Busy that day: ${elsewhere}` : undefined}
                onClick={() =>
                  onChange(on ? selected.filter((id) => id !== person.id) : [...selected, person.id])
                }
                className={cn(
                  "inline-flex items-center gap-1 rounded-full border px-3 py-1 text-sm transition-colors",
                  on
                    ? "border-oxblood bg-oxblood text-paper"
                    : elsewhere
                      ? "border-warning/40 bg-warning-subtle text-ink hover:border-warning"
                      : "border-line bg-surface text-ink hover:border-ink-soft",
                )}
              >
                {elsewhere ? (
                  <AlertTriangle className={cn("size-3.5", on ? "text-paper" : "text-warning")} aria-hidden />
                ) : null}
                {person.name}
                {person.detail ? (
                  <span className={cn(on ? "text-paper/70" : "text-ink-soft")}>{person.detail}</span>
                ) : null}
                {elsewhere ? <span className="sr-only">, busy that day: {elsewhere}</span> : null}
              </button>
            );
          })}
        </div>
      )}
      {busyHere.length > 0 ? (
        <ul className="text-ink-soft text-caption mt-2 space-y-0.5">
          {busyHere.map((p) => (
            <li key={p.id}>
              <span className="text-warning font-medium">Busy:</span> {p.name} is on {busy?.get(p.id)}
            </li>
          ))}
        </ul>
      ) : null}
    </fieldset>
  );
}

function describe(clash: S["Clash"]): string {
  const where = `${formatDisplayName(clash.other_order_title)} (${clash.other_function_name})`;
  if (clash.type === "crew") return `${clash.crew_member_name} is already booked for ${where}.`;
  if (clash.type === "staff") return `${clash.staff_name ?? "A team member"} is already on ${where}.`;
  return `${where} is on the same day.`;
}

/** Clashes are warnings: the studio can still book (PRD D: warn before double-booking). */
export function ClashList({ clashes, className }: { clashes: S["Clash"][]; className?: string }) {
  if (clashes.length === 0) return null;
  const people = clashes.filter((c) => c.type !== "date");
  const dates = clashes.filter((c) => c.type === "date");
  const firm = clashes.filter((c) => !c.tentative);
  return (
    <div
      role="status"
      className={cn("border-warning/30 bg-warning-subtle rounded-lg border px-3 py-2 text-sm", className)}
    >
      <p className="text-warning flex items-center gap-1.5 font-medium">
        <AlertTriangle className="size-4" aria-hidden />
        {firm.some((c) => c.type !== "date")
          ? "Double-booked"
          : firm.length > 0
            ? "Another booking that day"
            : "A query is on the same day"}
      </p>
      <ul className="text-ink mt-1 space-y-0.5">
        {[...people, ...dates].map((clash, i) => (
          <li
            key={`${clash.type}-${clash.other_order_id}-${clash.crew_member_id ?? clash.staff_membership_id ?? i}`}
          >
            {formatDate(clash.event_date)}: {describe(clash)}
            {clash.tentative ? <span className="text-ink-soft"> (query, tentative)</span> : null}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Stage names and colours, used everywhere a booking's stage shows (badges carry text and a dot). */
export const STATUS_LABEL: Record<S["OrderStatus"], string> = {
  quoted: "Query",
  confirmed: "Booked",
  completed: "Completed",
  cancelled: "Cancelled",
  declined: "Declined",
};

export const STATUS_VARIANT: Record<S["OrderStatus"], "success" | "neutral" | "warning" | "info"> = {
  quoted: "warning",
  confirmed: "success",
  completed: "info",
  cancelled: "neutral",
  declined: "neutral",
};

export function StatusBadge({ status }: { status: S["OrderStatus"] }) {
  return <Badge variant={STATUS_VARIANT[status]}>{STATUS_LABEL[status]}</Badge>;
}
