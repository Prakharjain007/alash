"use client";

import { CalendarDays, Clock, MapPin } from "lucide-react";
import Link from "next/link";

import { Panel, Section } from "@/components/layout/page";
import { EmptyState } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import type { S } from "@/features/studio-data";
import { formatShortDate, formatTime } from "@/lib/format";
import { cn } from "@/lib/utils";

import { daysBetween, hasNobody, relativeDay } from "./derive";

const WEEKDAY_LONG: Record<string, string> = {
  Sun: "Sunday",
  Mon: "Monday",
  Tue: "Tuesday",
  Wed: "Wednesday",
  Thu: "Thursday",
  Fri: "Friday",
  Sat: "Saturday",
};
const MONTH_LONG: Record<string, string> = {
  Jan: "January",
  Feb: "February",
  Mar: "March",
  Apr: "April",
  May: "May",
  Jun: "June",
  Jul: "July",
  Aug: "August",
  Sep: "September",
  Oct: "October",
  Nov: "November",
  Dec: "December",
};
const AGENDA_DAYS = 12;

function who(e: S["CalendarEntry"]): string {
  return [...e.staff, ...e.crew].join(", ");
}

/**
 * The top of Today: the date itself, set large on oxblood, with a one-line summary of the day.
 * The h1 stays "Today" so the page has one clear title.
 */
export function TodayMasthead({
  today,
  todays,
  next,
  action,
}: {
  today: string;
  todays: S["CalendarEntry"][];
  next?: S["CalendarEntry"];
  action?: React.ReactNode;
}) {
  const d = formatShortDate(today);
  return (
    <header className="bg-oxblood text-paper shadow-card relative overflow-hidden rounded-2xl px-6 py-6 sm:px-8 sm:py-7">
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div className="flex items-end gap-5 sm:gap-7">
          <p
            aria-hidden
            className="font-display text-[clamp(5rem,12vw,8.5rem)] leading-[0.8] font-semibold [font-variant-numeric:lining-nums_proportional-nums]"
          >
            {d.day}
          </p>
          <div className="space-y-1 pb-1">
            <h1 className="text-champagne font-sans text-sm font-medium tracking-normal">Today</h1>
            <p className="font-display text-3xl leading-9 font-semibold sm:text-4xl sm:leading-10">
              {WEEKDAY_LONG[d.weekday] ?? d.weekday}
            </p>
            <p className="text-paper/75 text-base">
              {MONTH_LONG[d.month] ?? d.month} {d.year}
            </p>
          </div>
        </div>
        {action}
      </div>
      <p className="border-paper/15 text-paper/85 mt-6 border-t pt-4 text-sm">
        {todays.length > 0 ? (
          <>
            <span className="text-paper font-semibold">
              {todays.length} {todays.length === 1 ? "shoot" : "shoots"} today.
            </span>{" "}
            {todays[0].start_time ? `First call ${formatTime(todays[0].start_time)}: ` : "First: "}
            {todays[0].function_name}, {todays[0].order_title}.
          </>
        ) : next ? (
          <>
            <span className="text-paper font-semibold">No shoots today.</span> Next:{" "}
            <Link href={`/bookings/${next.order_id}`} className="text-paper underline underline-offset-4">
              {next.function_name}, {next.order_title}
            </Link>{" "}
            {relativeDay(today, next.event_date).toLowerCase()}.
          </>
        ) : (
          <span className="text-paper font-semibold">Nothing is booked in the next 45 days.</span>
        )}
      </p>
    </header>
  );
}

/** One function in the agenda: time, name, wedding, venue and who is on it. */
function AgendaItem({ e, showCrewGaps }: { e: S["CalendarEntry"]; showCrewGaps: boolean }) {
  const time = [formatTime(e.start_time), formatTime(e.end_time)].filter(Boolean).join(" to ");
  const people = who(e);
  return (
    <li className="hover:bg-paper relative grid gap-x-5 gap-y-1 px-5 py-4 sm:grid-cols-[6.5rem_minmax(0,1fr)] sm:px-6">
      <p className="text-ink flex items-center gap-1.5 text-sm font-medium tabular-nums sm:block">
        <Clock className="text-ink-muted size-3.5 sm:hidden" aria-hidden />
        {time || <span className="text-ink-muted font-normal">Time not set</span>}
      </p>
      <div className="min-w-0 space-y-1">
        <Link
          href={`/bookings/${e.order_id}`}
          className="text-ink font-display text-xl leading-6 font-semibold underline-offset-4 after:absolute after:inset-0 hover:underline"
        >
          {e.function_name}
        </Link>
        <p className="text-ink-soft flex flex-wrap items-center gap-2 text-sm">
          {e.order_title}
          {e.tentative ? <Badge variant="warning">Tentative</Badge> : null}
        </p>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
          {e.venue ? (
            <span className="text-ink-soft inline-flex items-center gap-1">
              <MapPin className="text-ink-muted size-3.5" aria-hidden />
              {e.venue}
            </span>
          ) : null}
          {people ? (
            <span className="text-ink-soft">{people}</span>
          ) : showCrewGaps && hasNobody(e) ? (
            <Badge variant="warning">Nobody assigned yet</Badge>
          ) : null}
        </div>
      </div>
    </li>
  );
}

/**
 * The next 45 days as a date-led agenda: each date set large on the left (day, month, weekday,
 * year and how far away), its functions on the right.
 */
export function DateAgenda({
  today,
  entries,
  showCrewGaps,
  isEmpty,
  canBook,
}: {
  today: string;
  entries: S["CalendarEntry"][];
  showCrewGaps: boolean;
  /** True when nothing at all is scheduled in the window (today included). */
  isEmpty: boolean;
  canBook: boolean;
}) {
  const days = new Map<string, S["CalendarEntry"][]>();
  for (const e of entries) days.set(e.event_date, [...(days.get(e.event_date) ?? []), e]);
  const dates = [...days.keys()].sort();
  const shown = dates.slice(0, AGENDA_DAYS);

  return (
    <Section
      icon={CalendarDays}
      id="agenda"
      title="Coming up"
      description="Every function in the next 45 days, by date."
      actions={
        <Link href="/calendar" className={buttonVariants({ variant: "outline", size: "sm" })}>
          Open calendar
        </Link>
      }
    >
      {isEmpty ? (
        <EmptyState
          title="Nothing scheduled yet"
          body={
            canBook
              ? "Book a wedding and its functions will line up here by date."
              : "Functions you're assigned to will show up here."
          }
          action={
            canBook ? (
              <Link href="/bookings/new" className={buttonVariants({ variant: "outline" })}>
                New booking
              </Link>
            ) : undefined
          }
        />
      ) : shown.length === 0 ? (
        <Panel>
          <p className="text-ink-soft text-sm">Nothing else is booked in the next 45 days.</p>
        </Panel>
      ) : (
        <ol className="space-y-4" aria-label="Upcoming dates">
          {shown.map((iso) => {
            const d = formatShortDate(iso);
            const soon = daysBetween(today, iso) <= 2;
            return (
              <li
                key={iso}
                className="bg-surface border-line shadow-card grid overflow-hidden rounded-2xl border sm:grid-cols-[9.5rem_minmax(0,1fr)]"
              >
                <div
                  className={cn(
                    "flex items-center gap-4 px-5 py-4 sm:flex-col sm:items-start sm:justify-center sm:gap-1 sm:px-6",
                    soon ? "bg-champagne-subtle" : "bg-surface-sunken/60",
                  )}
                >
                  <p className="font-display text-ink text-6xl leading-none font-semibold [font-variant-numeric:lining-nums_proportional-nums]">
                    {d.day}
                  </p>
                  <div>
                    <p className="font-display text-ink text-2xl leading-7 font-semibold">{d.month}</p>
                    <p className="text-ink-soft text-sm">
                      {WEEKDAY_LONG[d.weekday] ?? d.weekday} {d.year}
                    </p>
                    <p
                      className={cn(
                        "text-caption mt-1 font-medium",
                        soon ? "text-champagne-deep" : "text-ink-muted",
                      )}
                    >
                      {relativeDay(today, iso)}
                    </p>
                  </div>
                </div>
                <ul
                  className="divide-line sm:border-line divide-y sm:border-l"
                  aria-label={`Functions on ${d.day} ${d.month}`}
                >
                  {(days.get(iso) ?? []).map((e) => (
                    <AgendaItem key={e.function_id} e={e} showCrewGaps={showCrewGaps} />
                  ))}
                </ul>
              </li>
            );
          })}
        </ol>
      )}
      {dates.length > shown.length ? (
        <p className="text-ink-soft text-sm">
          {dates.length - shown.length} more dates in the{" "}
          <Link href="/calendar" className="text-burgundy font-medium hover:underline">
            calendar
          </Link>
          .
        </p>
      ) : null}
    </Section>
  );
}
