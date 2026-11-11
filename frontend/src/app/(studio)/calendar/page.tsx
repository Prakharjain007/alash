"use client";

import { AlertTriangle, ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { EmptyState, ErrorState } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import { useCalendar, type S } from "@/features/studio-data";
import { formatTime, toIsoDate } from "@/lib/format";
import { cn } from "@/lib/utils";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const MONTH_NAMES = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

/** Weeks start on Monday; the grid covers whole weeks around the month. */
function monthGrid(year: number, month: number): Date[] {
  const first = new Date(year, month, 1);
  const offset = (first.getDay() + 6) % 7;
  const start = new Date(year, month, 1 - offset);
  const last = new Date(year, month + 1, 0);
  const cells = offset + last.getDate();
  const total = Math.ceil(cells / 7) * 7;
  return Array.from(
    { length: total },
    (_, i) => new Date(start.getFullYear(), start.getMonth(), start.getDate() + i),
  );
}

/**
 * People on more than one function that day, from the entries already loaded. Same rule as the
 * booking form's clash check: a warning, never a block.
 */
function doubleBooked(entries: S["CalendarEntry"][]): string[] {
  const seen = new Map<string, number>();
  for (const e of entries)
    for (const name of new Set([...e.crew, ...e.staff])) seen.set(name, (seen.get(name) ?? 0) + 1);
  return [...seen.entries()].filter(([, n]) => n > 1).map(([name]) => name);
}

function ClashMarker({ entries }: { entries: S["CalendarEntry"][] }) {
  const people = doubleBooked(entries);
  const weddings = new Set(entries.map((e) => e.order_id)).size;
  if (people.length > 0) {
    const text = `Double-booked: ${people.join(", ")}`;
    return (
      <p className="text-warning text-caption flex items-center gap-1 font-medium" title={text}>
        <AlertTriangle className="size-3.5 shrink-0" aria-hidden />
        <span className="truncate">{text}</span>
      </p>
    );
  }
  if (weddings > 1) return <p className="text-ink-soft text-caption">{weddings} weddings</p>;
  return null;
}

export default function CalendarPage() {
  const can = useCan();
  const now = new Date();
  const [cursor, setCursor] = useState({ year: now.getFullYear(), month: now.getMonth() });
  const days = monthGrid(cursor.year, cursor.month);
  const query = useCalendar(toIsoDate(days[0]), toIsoDate(days[days.length - 1]));
  const byDate = new Map<string, S["CalendarEntry"][]>();
  for (const e of query.data ?? []) byDate.set(e.event_date, [...(byDate.get(e.event_date) ?? []), e]);
  const today = toIsoDate(now);
  const label = `${MONTH_NAMES[cursor.month]} ${cursor.year}`;
  const isThisMonth = cursor.year === now.getFullYear() && cursor.month === now.getMonth();
  const move = (delta: number) => {
    const d = new Date(cursor.year, cursor.month + delta, 1);
    setCursor({ year: d.getFullYear(), month: d.getMonth() });
  };
  const monthEntries = (query.data ?? []).filter(
    (e) => Number(e.event_date.slice(5, 7)) - 1 === cursor.month,
  );
  const monthDates = [...new Set(monthEntries.map((e) => e.event_date))];

  return (
    <PageContainer>
      <PageHeader
        title="Calendar"
        description="Every function by date. Double-booked crew and team are flagged on the day."
        actions={
          can("bookings.write") ? (
            <Link href="/bookings/new" className={buttonVariants()}>
              New booking
            </Link>
          ) : null
        }
      />

      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-ink text-section font-semibold" aria-live="polite">
            {label}
          </h2>
          <div className="flex items-center gap-2">
            {!isThisMonth ? (
              <Button
                variant="outline"
                onClick={() => setCursor({ year: now.getFullYear(), month: now.getMonth() })}
              >
                This month
              </Button>
            ) : null}
            <Button variant="outline" size="icon" aria-label="Previous month" onClick={() => move(-1)}>
              <ChevronLeft className="size-4" />
            </Button>
            <Button variant="outline" size="icon" aria-label="Next month" onClick={() => move(1)}>
              <ChevronRight className="size-4" />
            </Button>
          </div>
        </div>

        {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}

        <Panel flush className="hidden md:block">
          <div className="bg-line grid grid-cols-7 gap-px" aria-busy={query.isFetching}>
            {WEEKDAYS.map((d) => (
              <div key={d} className="bg-surface text-ink-soft px-2 py-2 text-sm font-medium">
                {d}
              </div>
            ))}
            {days.map((day) => {
              const iso = toIsoDate(day);
              const inMonth = day.getMonth() === cursor.month;
              const entries = byDate.get(iso) ?? [];
              const isToday = iso === today;
              return (
                <div
                  key={iso}
                  className={cn("min-h-28 space-y-1 p-1.5", inMonth ? "bg-surface" : "bg-paper")}
                >
                  <p
                    className={cn(
                      "font-display inline-flex h-6 min-w-6 items-center justify-center rounded-full px-1 text-lg leading-none",
                      inMonth ? "text-ink" : "text-ink-muted",
                      isToday && "bg-champagne-subtle text-champagne-deep font-semibold",
                    )}
                  >
                    {day.getDate()}
                    {isToday ? <span className="sr-only"> (today)</span> : null}
                  </p>
                  {entries.length > 0 ? <ClashMarker entries={entries} /> : null}
                  <ul className="space-y-1">
                    {entries.map((e) => (
                      <li key={e.function_id}>
                        <Link
                          href={`/bookings/${e.order_id}`}
                          title={`${e.function_name}: ${e.order_title}${e.tentative ? " (tentative, a query)" : ""}`}
                          className={cn(
                            "text-caption block truncate rounded-md px-1.5 py-1",
                            e.tentative
                              ? "border-warning/60 bg-warning-subtle text-ink hover:bg-warning-subtle/70 border border-dashed"
                              : "bg-oxblood text-paper hover:bg-oxblood-hover",
                          )}
                        >
                          {e.function_name}
                          {e.tentative ? " (tentative)" : ""}: {e.order_title}
                        </Link>
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        </Panel>

        <div className="md:hidden">
          {monthEntries.length === 0 && !query.isPending ? (
            <EmptyState title="Nothing booked this month" body="Use the arrows to see other months." />
          ) : null}
          {monthDates.length > 0 ? (
            <ol className="space-y-3" aria-label={`Functions in ${label}`}>
              {monthDates.map((date) => {
                const entries = monthEntries.filter((e) => e.event_date === date);
                return (
                  <li key={date} className="grid grid-cols-[3rem_1fr] gap-3">
                    <p
                      className={cn(
                        "font-display pt-2 text-2xl leading-none font-semibold",
                        date === today ? "text-champagne-deep" : "text-ink",
                      )}
                    >
                      {Number(date.slice(8))}
                    </p>
                    <Panel flush>
                      <div className="border-line border-b px-4 py-1.5 empty:hidden">
                        <ClashMarker entries={entries} />
                      </div>
                      <ul className="divide-line divide-y">
                        {entries.map((e) => (
                          <li key={e.function_id} className="relative px-4 py-3">
                            <Link
                              href={`/bookings/${e.order_id}`}
                              className="text-ink font-medium after:absolute after:inset-0"
                            >
                              {e.function_name}: {e.order_title}
                            </Link>{" "}
                            {e.tentative ? <Badge variant="warning">Tentative</Badge> : null}
                            <p className="text-ink-soft text-sm">
                              {[formatTime(e.start_time), e.venue].filter(Boolean).join(", ") ||
                                "Time and venue not set"}
                            </p>
                          </li>
                        ))}
                      </ul>
                    </Panel>
                  </li>
                );
              })}
            </ol>
          ) : null}
        </div>
      </div>
    </PageContainer>
  );
}
