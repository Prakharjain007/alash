"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useCalendar, useCrew, type S } from "@/features/studio-data";
import { formatDate, formatDisplayName, formatShortDate, formatTime } from "@/lib/format";

type Entry = S["CalendarEntry"];
const SPANS = [
  { days: 14, label: "2 weeks" },
  { days: 30, label: "30 days" },
  { days: 90, label: "90 days" },
] as const;

function iso(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** One function as a day-sheet line: the date first, then what, when and where. */
function Row({ e, clash }: { e: Entry; clash?: boolean }) {
  const d = formatShortDate(e.event_date);
  const time = [formatTime(e.start_time), formatTime(e.end_time)].filter(Boolean).join(" to ");
  return (
    <li className="grid grid-cols-[3rem_minmax(0,1fr)] items-start gap-3 py-2.5">
      <time dateTime={e.event_date} className="text-center leading-tight" title={formatDate(e.event_date)}>
        <span className="font-display text-ink block text-2xl font-semibold tabular-nums">{d.day}</span>
        <span className="text-ink-soft text-caption block">
          {d.month} {d.weekday}
        </span>
      </time>
      <div className="min-w-0 space-y-0.5">
        <Link
          href={`/bookings/${e.order_id}`}
          className="text-ink block font-medium wrap-anywhere hover:underline"
        >
          {e.function_name}: {formatDisplayName(e.order_title)}
        </Link>
        <p className="text-ink-soft text-sm wrap-anywhere">
          {[time, e.venue].filter(Boolean).join(", ") || "Time and venue to be added"}
        </p>
        {e.tentative || clash ? (
          <p className="flex flex-wrap gap-1.5 pt-0.5">
            {e.tentative ? <Badge variant="warning">Tentative</Badge> : null}
            {clash ? <Badge variant="warning">Double-booked that day</Badge> : null}
          </p>
        ) : null}
      </div>
    </li>
  );
}

/** Crew, Schedule: every crew member's coming functions in one place, and functions nobody covers yet. */
export default function CrewSchedulePage() {
  const [days, setDays] = useState<number>(30);
  const [today] = useState(() => new Date());
  const start = iso(today);
  const end = iso(new Date(today.getFullYear(), today.getMonth(), today.getDate() + days));
  const calendar = useCalendar(start, end);
  const crew = useCrew();
  const byCrew = useMemo(() => {
    const map = new Map<string, Entry[]>();
    for (const e of calendar.data ?? [])
      for (const id of e.crew_ids ?? []) map.set(id, [...(map.get(id) ?? []), e]);
    return map;
  }, [calendar.data]);
  const uncovered = (calendar.data ?? []).filter((e) => !e.crew.length && !e.staff.length);
  const people = (crew.data ?? [])
    .map((c) => ({ c, items: byCrew.get(c.id) ?? [] }))
    .sort((a, b) => b.items.length - a.items.length || a.c.name.localeCompare(b.c.name));

  return (
    <PageContainer>
      <PageHeader
        title="Crew schedule"
        description="Who is shooting what, across every booking. Functions with nobody on them are listed first."
        back={{ href: "/crew", label: "Crew" }}
        actions={
          <Link href="/calendar" className={buttonVariants({ variant: "outline" })}>
            Open calendar
          </Link>
        }
      />
      <Tabs value={String(days)} onValueChange={(v) => setDays(Number(v))}>
        <TabsList aria-label="How far ahead">
          {SPANS.map((s) => (
            <TabsTrigger key={s.days} value={String(s.days)}>
              {s.label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      {calendar.isPending || crew.isPending ? <RowsSkeleton rows={5} /> : null}
      {calendar.isError ? <ErrorState error={calendar.error} onRetry={() => calendar.refetch()} /> : null}
      {calendar.data && crew.data ? (
        <div className="space-y-4">
          {uncovered.length ? (
            <Panel className="space-y-2">
              <h2 className="text-subsection text-warning font-semibold">
                No one on these yet ({uncovered.length})
              </h2>
              <ul className="divide-line divide-y">
                {uncovered.map((e) => (
                  <Row key={e.function_id} e={e} />
                ))}
              </ul>
            </Panel>
          ) : null}
          {people.length === 0 ? (
            <EmptyState
              tone="info"
              title="No crew yet"
              body="Add crew members on the Crew page, then assign them to functions."
            />
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {people.map(({ c, items }) => (
                <Panel key={c.id} className="space-y-2">
                  <div className="flex items-baseline justify-between gap-2">
                    <h2 className="text-subsection text-ink font-semibold">{c.name}</h2>
                    <span className="text-ink-soft text-caption">
                      {c.role} ·{" "}
                      {items.length === 0
                        ? "free"
                        : `${items.length} function${items.length === 1 ? "" : "s"}`}
                    </span>
                  </div>
                  {items.length ? (
                    <ul className="divide-line divide-y">
                      {items.map((e) => (
                        <Row
                          key={e.function_id}
                          e={e}
                          // Same rule as the booking clash check: another booking on the same date.
                          clash={items.some(
                            (o) => o.event_date === e.event_date && o.order_id !== e.order_id,
                          )}
                        />
                      ))}
                    </ul>
                  ) : (
                    <p className="text-ink-muted text-sm">Nothing booked in this period.</p>
                  )}
                </Panel>
              ))}
            </div>
          )}
        </div>
      ) : null}
    </PageContainer>
  );
}
