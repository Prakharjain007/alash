"use client";

import { AlertTriangle, ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { EmptyState, ErrorState } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useCan } from "@/features/auth/me-context";
import { useCalendar, useCalendarLayers, type S } from "@/features/studio-data";
import { formatDate, formatPaise, formatTime, toIsoDate } from "@/lib/format";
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

type Layer = S["CalendarItem"]["kind"];
const LAYER_LABEL: Record<Layer, string> = {
  payments: "Payments due",
  tasks: "Tasks",
  selection: "Selection deadlines",
  expiry: "Gallery expiry",
};
/** A small dot per layer (with the text label beside it, so colour is never the only signal). */
const LAYER_DOT: Record<Layer, string> = {
  payments: "bg-warning",
  tasks: "bg-info",
  selection: "bg-burgundy",
  expiry: "bg-ink-muted",
};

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

function ClashMarker({ entries, wrap }: { entries: S["CalendarEntry"][]; wrap?: boolean }) {
  const people = doubleBooked(entries);
  if (people.length === 0) return null;
  const text = `Double-booked: ${people.join(", ")}`;
  return (
    <p className="text-warning text-caption flex items-start gap-1 font-medium" title={text}>
      <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden />
      <span className={wrap ? undefined : "line-clamp-2"}>{text}</span>
    </p>
  );
}

function itemHref(item: S["CalendarItem"]): string {
  if (item.kind === "payments" && item.invoice_id) return `/billing/invoices/${item.invoice_id}`;
  if (item.kind === "tasks") return item.order_id ? `/bookings/${item.order_id}` : "/tasks";
  if (item.order_id) return `/bookings/${item.order_id}?tab=gallery`;
  return "/calendar";
}

function LayerLine({ item, compact }: { item: S["CalendarItem"]; compact?: boolean }) {
  return (
    <Link
      href={itemHref(item)}
      className={cn(
        "hover:bg-surface-sunken flex items-start gap-1.5 rounded-md",
        compact ? "text-caption px-1 py-0.5" : "px-2 py-1.5 text-sm",
      )}
    >
      <span className={cn("mt-1.5 size-1.5 shrink-0 rounded-full", LAYER_DOT[item.kind])} aria-hidden />
      <span className="min-w-0">
        <span className={cn("text-ink", compact && "line-clamp-1")}>
          {item.title}
          {item.overdue ? <span className="text-danger"> (overdue)</span> : null}
        </span>
        {!compact && (item.subtitle || item.amount_paise) ? (
          <span className="text-ink-soft text-caption block">
            {[item.subtitle, item.amount_paise ? `${formatPaise(item.amount_paise)} due` : null]
              .filter(Boolean)
              .join(" · ")}
          </span>
        ) : null}
      </span>
    </Link>
  );
}

function FunctionChip({ e }: { e: S["CalendarEntry"] }) {
  return (
    <Link
      href={`/bookings/${e.order_id}`}
      title={`${e.function_name}: ${e.order_title}${e.tentative ? " (tentative, a query)" : ""}`}
      aria-label={`${e.function_name}${e.tentative ? " (tentative)" : ""}: ${e.order_title}`}
      className={cn(
        "text-caption block rounded-md px-1.5 py-1 leading-tight",
        e.tentative
          ? "border-warning/60 bg-warning-subtle text-ink hover:bg-warning-subtle/70 border border-dashed"
          : "bg-oxblood text-paper hover:bg-oxblood-hover",
      )}
    >
      <span className="block truncate font-medium">
        {e.function_name}
        {e.tentative ? " (tentative)" : ""}
      </span>
      <span className={cn("block truncate", e.tentative ? "text-ink-soft" : "text-paper/75")}>
        {e.order_title}
      </span>
    </Link>
  );
}

/** Everything on one day: functions with their people, then payments, tasks and deadlines. */
function DayPanel({
  date,
  entries,
  items,
  onClose,
}: {
  date: string | null;
  entries: S["CalendarEntry"][];
  items: S["CalendarItem"][];
  onClose: () => void;
}) {
  const can = useCan();
  return (
    <Sheet open={date !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="bg-paper w-full gap-0 overflow-y-auto p-0 sm:max-w-md">
        <SheetHeader className="border-line border-b px-5 py-4 pr-12 sm:px-6">
          <SheetTitle>{date ? formatDate(date) : ""}</SheetTitle>
          <SheetDescription>
            {entries.length === 1 ? "1 function" : `${entries.length} functions`}
            {items.length > 0 ? `, ${items.length} other ${items.length === 1 ? "item" : "items"}` : ""}
          </SheetDescription>
        </SheetHeader>
        <div className="space-y-5 px-5 py-5 sm:px-6">
          <ClashMarker entries={entries} wrap />
          {entries.length === 0 && items.length === 0 ? (
            <p className="text-ink-soft text-sm">Nothing on this day.</p>
          ) : null}
          {entries.length > 0 ? (
            <ul className="space-y-3">
              {entries.map((e) => (
                <li key={e.function_id} className="border-line bg-surface rounded-lg border p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-ink text-subsection font-semibold">{e.function_name}</p>
                    {e.tentative ? <Badge variant="warning">Tentative</Badge> : null}
                  </div>
                  <p className="text-ink text-sm">{e.order_title}</p>
                  <dl className="mt-2 grid grid-cols-[5rem_1fr] gap-x-3 gap-y-1 text-sm">
                    <dt className="text-ink-soft">Client</dt>
                    <dd className="text-ink">{e.client_name}</dd>
                    <dt className="text-ink-soft">Time</dt>
                    <dd className="text-ink tabular-nums">
                      {[formatTime(e.start_time), formatTime(e.end_time)].filter(Boolean).join(" to ") ||
                        "Not set"}
                    </dd>
                    <dt className="text-ink-soft">Venue</dt>
                    <dd className="text-ink">{e.venue ?? "Not set"}</dd>
                    <dt className="text-ink-soft">Crew</dt>
                    <dd className="text-ink">{e.crew.length ? e.crew.join(", ") : "None yet"}</dd>
                    <dt className="text-ink-soft">Team</dt>
                    <dd className="text-ink">{e.staff.length ? e.staff.join(", ") : "None yet"}</dd>
                  </dl>
                  <Link
                    href={`/bookings/${e.order_id}`}
                    className={cn(buttonVariants({ variant: "outline", size: "sm" }), "mt-3")}
                  >
                    Open booking
                  </Link>
                </li>
              ))}
            </ul>
          ) : null}
          {items.length > 0 ? (
            <section aria-label="Also due" className="space-y-1">
              <h3 className="text-ink text-subsection font-semibold">Also due</h3>
              {items.map((item, i) => (
                <LayerLine key={`${item.kind}-${item.title}-${i}`} item={item} />
              ))}
            </section>
          ) : null}
          {can("bookings.write") ? (
            <Link href="/bookings/new" className={buttonVariants({ variant: "outline" })}>
              New booking
            </Link>
          ) : null}
        </div>
      </SheetContent>
    </Sheet>
  );
}

export default function CalendarPage() {
  const can = useCan();
  const now = new Date();
  const [cursor, setCursor] = useState({ year: now.getFullYear(), month: now.getMonth() });
  const [view, setView] = useState<"month" | "list">("month");
  const [off, setOff] = useState<Set<Layer>>(new Set());
  const [openDay, setOpenDay] = useState<string | null>(null);
  const days = monthGrid(cursor.year, cursor.month);
  const start = toIsoDate(days[0]);
  const end = toIsoDate(days[days.length - 1]);
  const query = useCalendar(start, end);
  const layers = useCalendarLayers(start, end);
  const allowed = layers.data?.kinds ?? [];
  const byDate = new Map<string, S["CalendarEntry"][]>();
  for (const e of query.data ?? []) byDate.set(e.event_date, [...(byDate.get(e.event_date) ?? []), e]);
  const itemsByDate = new Map<string, S["CalendarItem"][]>();
  for (const it of layers.data?.items ?? [])
    if (!off.has(it.kind)) itemsByDate.set(it.day, [...(itemsByDate.get(it.day) ?? []), it]);
  const today = toIsoDate(now);
  const label = `${MONTH_NAMES[cursor.month]} ${cursor.year}`;
  const isThisMonth = cursor.year === now.getFullYear() && cursor.month === now.getMonth();
  const move = (delta: number) => {
    const d = new Date(cursor.year, cursor.month + delta, 1);
    setCursor({ year: d.getFullYear(), month: d.getMonth() });
  };
  const inMonth = (iso: string) => Number(iso.slice(5, 7)) - 1 === cursor.month;
  const listDates = [
    ...new Set([...[...byDate.keys()].filter(inMonth), ...[...itemsByDate.keys()].filter(inMonth)]),
  ].sort();
  const toggle = (kind: Layer) =>
    setOff((prev) => {
      const next = new Set(prev);
      if (next.has(kind)) next.delete(kind);
      else next.add(kind);
      return next;
    });

  const list = (
    <>
      {listDates.length === 0 && !query.isPending ? (
        <EmptyState title="Nothing this month" body="Use the arrows to see other months." />
      ) : null}
      {listDates.length > 0 ? (
        <ol className="space-y-3" aria-label={`Everything in ${label}`}>
          {listDates.map((date) => {
            const entries = byDate.get(date) ?? [];
            const items = itemsByDate.get(date) ?? [];
            return (
              <li key={date} className="grid grid-cols-[3.5rem_1fr] gap-3">
                <button
                  type="button"
                  onClick={() => setOpenDay(date)}
                  className="hover:bg-surface-sunken rounded-lg pt-2 text-left"
                  aria-label={`Open ${formatDate(date)}`}
                >
                  <span
                    className={cn(
                      "font-display block text-2xl leading-none font-semibold",
                      date === today ? "text-champagne-deep" : "text-ink",
                    )}
                  >
                    {Number(date.slice(8))}
                  </span>
                  <span className="text-ink-soft text-caption">
                    {WEEKDAYS[(new Date(`${date}T00:00:00`).getDay() + 6) % 7]}
                  </span>
                </button>
                <Panel flush>
                  {doubleBooked(entries).length > 0 ? (
                    <div className="border-line border-b px-4 py-1.5">
                      <ClashMarker entries={entries} wrap />
                    </div>
                  ) : null}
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
                          {[formatTime(e.start_time), e.venue, e.crew.join(", ")]
                            .filter(Boolean)
                            .join(" · ") || "Time and venue not set"}
                        </p>
                      </li>
                    ))}
                    {items.length > 0 ? (
                      <li className="px-2 py-2">
                        {items.map((item, i) => (
                          <LayerLine key={`${item.kind}-${item.title}-${i}`} item={item} />
                        ))}
                      </li>
                    ) : null}
                  </ul>
                </Panel>
              </li>
            );
          })}
        </ol>
      ) : null}
    </>
  );

  return (
    <PageContainer>
      <PageHeader
        title="Calendar"
        description="Every function by date, with payments, tasks and deadlines. Double-booked crew and team are flagged on the day."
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
          <div className="flex flex-wrap items-center gap-2">
            <Tabs
              value={view}
              onValueChange={(v) => setView(v as "month" | "list")}
              className="hidden md:flex"
            >
              <TabsList aria-label="Calendar view">
                <TabsTrigger value="month">Month</TabsTrigger>
                <TabsTrigger value="list">List</TabsTrigger>
              </TabsList>
            </Tabs>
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

        {allowed.length > 0 ? (
          <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Show on the calendar">
            <span className="text-ink-soft mr-1 text-sm">Show:</span>
            {allowed.map((kind) => {
              const on = !off.has(kind);
              return (
                <button
                  key={kind}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggle(kind)}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm transition-colors",
                    on ? "border-ink-soft bg-surface text-ink" : "border-line bg-paper text-ink-muted",
                  )}
                >
                  <span
                    className={cn("size-2 rounded-full", on ? LAYER_DOT[kind] : "bg-line-strong")}
                    aria-hidden
                  />
                  {LAYER_LABEL[kind]}
                </button>
              );
            })}
          </div>
        ) : null}

        {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}

        {view === "month" ? (
          <Panel flush className="hidden md:block">
            <div className="bg-line grid grid-cols-7 gap-px" aria-busy={query.isFetching}>
              {WEEKDAYS.map((d) => (
                <div key={d} className="bg-surface text-ink-soft px-2 py-2 text-sm font-medium">
                  {d}
                </div>
              ))}
              {days.map((day) => {
                const iso = toIsoDate(day);
                const thisMonth = day.getMonth() === cursor.month;
                const entries = byDate.get(iso) ?? [];
                const items = itemsByDate.get(iso) ?? [];
                const count = entries.length + items.length;
                const isToday = iso === today;
                const shown = entries.slice(0, 2);
                const more = entries.length - shown.length;
                return (
                  <div
                    key={iso}
                    className={cn("min-h-32 min-w-0 space-y-1 p-1.5", thisMonth ? "bg-surface" : "bg-paper")}
                  >
                    <div className="flex items-center justify-between gap-1">
                      <p
                        className={cn(
                          "font-display inline-flex h-6 min-w-6 items-center justify-center rounded-full px-1 text-lg leading-none",
                          thisMonth ? "text-ink" : "text-ink-muted",
                          isToday && "bg-champagne-subtle text-champagne-deep font-semibold",
                        )}
                      >
                        {day.getDate()}
                        {isToday ? <span className="sr-only"> (today)</span> : null}
                      </p>
                      {count > 0 ? (
                        <button
                          type="button"
                          onClick={() => setOpenDay(iso)}
                          className="bg-surface-sunken text-ink hover:bg-line text-caption rounded-full px-2 py-0.5 tabular-nums"
                          aria-label={`Open ${formatDate(iso)}: ${count} ${count === 1 ? "item" : "items"}`}
                        >
                          All: {count}
                        </button>
                      ) : null}
                    </div>
                    <ClashMarker entries={entries} />
                    <ul className="space-y-1">
                      {shown.map((e) => (
                        <li key={e.function_id}>
                          <FunctionChip e={e} />
                        </li>
                      ))}
                    </ul>
                    {more > 0 ? (
                      <button
                        type="button"
                        onClick={() => setOpenDay(iso)}
                        className="text-ink-soft hover:text-ink text-caption px-1"
                      >
                        +{more} more
                      </button>
                    ) : null}
                    {items.slice(0, 2).map((item, i) => (
                      <LayerLine key={`${item.kind}-${item.title}-${i}`} item={item} compact />
                    ))}
                    {items.length > 2 ? (
                      <button
                        type="button"
                        onClick={() => setOpenDay(iso)}
                        className="text-ink-soft hover:text-ink text-caption px-1"
                      >
                        +{items.length - 2} due
                      </button>
                    ) : null}
                  </div>
                );
              })}
            </div>
          </Panel>
        ) : null}

        <div className={view === "month" ? "md:hidden" : undefined}>{list}</div>
      </div>

      <DayPanel
        date={openDay}
        entries={openDay ? (byDate.get(openDay) ?? []) : []}
        items={openDay ? (itemsByDate.get(openDay) ?? []) : []}
        onClose={() => setOpenDay(null)}
      />
    </PageContainer>
  );
}
