"use client";

import { PencilLine, UserPlus } from "lucide-react";

import { RowActions } from "@/components/shared/row-actions";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import styles from "@/features/bookings/booking-surface.module.css";
import type { S } from "@/features/studio-data";
import { formatDate, formatPaise, formatShortDate, formatTime, whatsappLink } from "@/lib/format";
import { cn } from "@/lib/utils";

import { ClashList } from "../parts";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

function crewMessage(booking: S["OrderOut"], fn: S["FunctionOut"], crew?: S["CrewRef"]): string {
  const when = [
    fn.event_date
      ? formatDate(fn.event_date) + (fn.date_tentative ? " (tentative)" : "")
      : "Date to be decided",
    [formatTime(fn.start_time), formatTime(fn.end_time)].filter(Boolean).join(" to "),
  ]
    .filter(Boolean)
    .join(", ");
  const lines = [
    `${booking.title}: ${fn.name}`,
    when,
    fn.venue ? `Venue: ${fn.venue}` : "",
    fn.map_url ? `Map: ${fn.map_url}` : "",
    crew?.role ? `Your role: ${crew.role}` : "",
    crew?.brief ? `Your brief: ${crew.brief}` : "",
    crew?.fee_paise != null ? `Your fee: ${formatPaise(crew.fee_paise)}` : "",
  ];
  const poc = booking.contacts[0];
  if (poc) lines.push(`Contact: ${poc.name}${poc.relation ? ` (${poc.relation})` : ""} ${poc.phone}`);
  return lines.filter(Boolean).join("\n");
}

type Day = { date: string | null; functions: S["FunctionOut"][] };

/** Functions grouped by day, in date order; undated ones last under "Date to be decided". */
export function groupByDay(functions: S["FunctionOut"][]): Day[] {
  const days = new Map<string | null, S["FunctionOut"][]>();
  for (const f of functions) days.set(f.event_date, [...(days.get(f.event_date) ?? []), f]);
  return [...days.entries()]
    .map(([date, fns]) => ({ date, functions: fns }))
    .sort((a, b) => (a.date === null ? 1 : b.date === null ? -1 : a.date.localeCompare(b.date)));
}

function DateTile({ date, next }: { date: string | null; next: boolean }) {
  if (!date)
    return (
      <div className={cn(styles.dateTile, "px-4 py-2 sm:self-start sm:px-3 sm:py-3 sm:text-center")}>
        <p className="text-warning text-sm leading-5 font-semibold">Date to be decided</p>
      </div>
    );
  const d = formatShortDate(date);
  return (
    <div
      data-next={next}
      className={cn(
        styles.dateTile,
        "flex flex-wrap items-baseline gap-x-2 px-4 py-2 sm:flex-col sm:flex-nowrap sm:items-center sm:justify-center sm:gap-0 sm:self-start sm:px-3 sm:py-3 sm:text-center",
      )}
    >
      <time dateTime={date} className="contents">
        <span className={cn("text-sm font-semibold", next ? "text-champagne-light" : "text-burgundy")}>
          {d.month} {d.year}
        </span>
        <span
          className={cn(
            "font-display order-first text-3xl leading-9 font-semibold tabular-nums sm:order-none sm:text-4xl sm:leading-11",
            next ? "text-paper" : "text-oxblood",
          )}
        >
          {d.day}
        </span>
        <span className={cn("text-sm", next ? "text-champagne-light" : "text-ink-soft")}>{d.weekday}</span>
      </time>
      {next ? <span className="text-paper text-caption font-medium sm:mt-1">Next up</span> : null}
    </div>
  );
}

function FunctionItem({
  booking,
  fn,
  clashes,
  writable,
  onEdit,
  onRemove,
  onAddCrew,
  onCrewTerms,
}: {
  booking: S["OrderOut"];
  fn: S["FunctionOut"];
  clashes?: S["Clash"][];
  writable: boolean;
  onEdit: () => void;
  onRemove: () => void;
  onAddCrew: () => void;
  onCrewTerms: (crew: S["CrewRef"]) => void;
}) {
  const time = [formatTime(fn.start_time), formatTime(fn.end_time)].filter(Boolean).join(" to ");
  return (
    <li className="grid gap-x-4 gap-y-2 py-4 first:pt-0 last:pb-0 lg:grid-cols-[minmax(0,1fr)_auto]">
      <div className="min-w-0 space-y-2">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <h3 className="text-ink text-subsection font-semibold wrap-anywhere">{fn.name}</h3>
          <span className="text-ink-soft text-sm tabular-nums">{time || "Time not set"}</span>
          {fn.date_tentative ? <Badge variant="warning">Tentative</Badge> : null}
        </div>
        {fn.notes ? <p className="text-ink-muted text-sm">{fn.notes}</p> : null}
        <dl className="grid grid-cols-[4.5rem_minmax(0,1fr)] gap-x-4 gap-y-1 text-sm">
          <dt className="text-ink-soft">Venue</dt>
          <dd className={fn.venue?.trim() ? "text-ink wrap-anywhere" : "text-ink-muted"}>
            {fn.venue?.trim() || "Not set"}
          </dd>
          <dt className="text-ink-soft">Crew</dt>
          <dd className="text-ink min-w-0">
            {fn.crew.length === 0 ? <span className="text-warning font-medium">Unassigned</span> : null}
            {/* One line per person: who, their role and brief, their fee, then send / edit. */}
            {fn.crew.length > 0 ? (
              <ul className="space-y-1.5">
                {fn.crew.map((c) => (
                  <li key={c.id} className="flex min-w-0 items-start gap-2">
                    <span className="min-w-0 flex-1">
                      <span className="font-medium">{c.name}</span>
                      <span className="text-ink-soft"> {c.role}</span>
                      {c.brief ? (
                        <span className="text-ink-muted block wrap-anywhere">Brief: {c.brief}</span>
                      ) : null}
                    </span>
                    {c.fee_paise != null ? (
                      <span className="text-ink-soft shrink-0 tabular-nums">{formatPaise(c.fee_paise)}</span>
                    ) : null}
                    {c.phone ? (
                      <a
                        href={whatsappLink(c.phone, crewMessage(booking, fn, c))}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-success hover:bg-success-subtle inline-flex size-6 shrink-0 items-center justify-center rounded-md"
                        aria-label={`Send ${fn.name} details to ${c.name} on WhatsApp`}
                        title="Send the day's details on WhatsApp"
                      >
                        <WhatsAppIcon className="size-4" aria-hidden />
                      </a>
                    ) : null}
                    {writable ? (
                      <button
                        type="button"
                        onClick={() => onCrewTerms(c)}
                        className="text-burgundy hover:bg-champagne-subtle inline-flex size-6 shrink-0 items-center justify-center rounded-md"
                        aria-label={`Fee and brief for ${c.name} at ${fn.name}`}
                        title="Fee and brief"
                      >
                        <PencilLine className="size-4" aria-hidden />
                      </button>
                    ) : null}
                  </li>
                ))}
              </ul>
            ) : null}
            {fn.crew.length > 1 && fn.crew.some((c) => c.fee_paise != null) ? (
              <p className="text-ink-soft mt-1.5 tabular-nums">
                Crew fees: {formatPaise(fn.crew.reduce((sum, c) => sum + (c.fee_paise ?? 0), 0))}
              </p>
            ) : null}
          </dd>
          <dt className="text-ink-soft">Team</dt>
          <dd className="text-ink">
            {fn.staff.length === 0 ? (
              <span className="text-ink-muted">None yet</span>
            ) : (
              fn.staff.map((s) => s.full_name ?? "Team member").join(", ")
            )}
          </dd>
        </dl>
        {clashes ? <ClashList clashes={clashes} className="mt-2" /> : null}
      </div>
      {writable ? (
        <div className="flex items-start gap-2 lg:justify-self-end">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onAddCrew}
            aria-label={`Add crew to ${fn.name}`}
          >
            <UserPlus data-icon="inline-start" aria-hidden />
            Add crew
          </Button>
          <RowActions
            label={`Actions for ${fn.name}`}
            actions={[
              { label: "Edit", onSelect: onEdit },
              {
                label: "Remove",
                onSelect: onRemove,
                destructive: true,
                hidden: booking.functions.length <= 1,
              },
            ]}
          />
        </div>
      ) : null}
    </li>
  );
}

/** One card per day: a date tile beside that day's functions. */
export function EventDays({
  booking,
  nextDate,
  clashes,
  writable,
  onEdit,
  onRemove,
  onAddCrew,
  onCrewTerms,
}: {
  booking: S["OrderOut"];
  nextDate: string | null;
  clashes: Map<string, S["Clash"][]>;
  writable: boolean;
  onEdit: (fn: S["FunctionOut"]) => void;
  onRemove: (fn: S["FunctionOut"]) => void;
  onAddCrew: (fn: S["FunctionOut"]) => void;
  onCrewTerms: (fn: S["FunctionOut"], crew: S["CrewRef"]) => void;
}) {
  return (
    <ol className="space-y-3">
      {groupByDay(booking.functions).map((day) => (
        <li
          key={day.date ?? "undated"}
          aria-label={day.date ? formatDate(day.date) : "Date to be decided"}
          className={cn(
            "daisyui daisy-card grid items-stretch gap-4 p-4 sm:grid-cols-[7.5rem_minmax(0,1fr)] sm:gap-6 sm:p-5",
            styles.card,
          )}
        >
          <DateTile date={day.date} next={day.date !== null && day.date === nextDate} />
          <ol className="divide-line min-w-0 divide-y">
            {day.functions.map((fn) => (
              <FunctionItem
                key={fn.id}
                booking={booking}
                fn={fn}
                clashes={clashes.get(fn.id)}
                writable={writable}
                onEdit={() => onEdit(fn)}
                onRemove={() => onRemove(fn)}
                onAddCrew={() => onAddCrew(fn)}
                onCrewTerms={(crew) => onCrewTerms(fn, crew)}
              />
            ))}
          </ol>
        </li>
      ))}
    </ol>
  );
}
