"use client";

import { AlertTriangle, ChevronLeft, ChevronRight, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { EmptyState, ErrorState } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useCan } from "@/features/auth/me-context";
import { BookingDetailsDialog, ContactsDialog } from "@/features/bookings/booking-edit-dialogs";
import { FunctionDialog } from "@/features/bookings/function-dialog";
import { useBooking, useCalendar, useCalendarLayers, type S } from "@/features/studio-data";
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
        "hover:bg-surface-sunken relative flex items-start gap-1.5 rounded-md",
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
              .join(" Â· ")}
          </span>
        ) : null}
      </span>
    </Link>
  );
}

function FunctionChip({ e, onSelect }: { e: S["CalendarEntry"]; onSelect: () => void }) {
  return (
    <button
      type="button"
      onClick={onSelect}
      title={`${e.function_name}: ${e.order_title}${e.tentative ? " (tentative, a query)" : ""}`}
      aria-label={`${e.function_name}${e.tentative ? " (tentative)" : ""}: ${e.order_title}`}
      className={cn(
        "text-caption relative block w-full rounded-md px-1.5 py-1 text-left leading-tight",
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
    </button>
  );
}

function CalendarEventCard({
  entry,
  highlighted,
}: {
  entry: S["CalendarEntry"];
  highlighted: boolean;
}) {
  const query = useBooking(entry.order_id);
  const can = useCan();
  const [edit, setEdit] = useState<"function" | "booking" | "contacts" | null>(null);
  const booking = query.data;
  const fn = booking?.functions.find((f) => f.id === entry.function_id);
  const phones = [
    ...new Set([booking?.couple_phone, booking?.couple_phone_2, booking?.client.phone].filter(Boolean)),
  ];
  const dates = booking?.functions.flatMap((f) => (f.event_date ? [f.event_date] : [])).sort() ?? [];
  const firstDate = dates[0];
  const lastDate = dates.at(-1);
  const status = booking
    ? {
        quoted: "Enquiry",
        confirmed: "Booked",
        completed: "Completed",
        cancelled: "Cancelled",
        declined: "Declined",
      }[booking.status]
    : null;
  const canEdit = can("bookings.write");
  const hasMoney = can("finance.read") && booking != null && booking.total_amount_paise !== null;
  const bookingHref = `/bookings/${entry.order_id}`;
  const time = [formatTime(entry.start_time), formatTime(entry.end_time)].filter(Boolean).join(" to ");
  const overview = (
    <div className="space-y-2.5">
      <dl className="bg-surface-sunken grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1.5 rounded-lg p-3 text-sm">
        <dt className="text-ink-soft">Client</dt>
        <dd className="font-medium break-words">{entry.client_name}</dd>
        {booking ? (
          <>
            <dt className="text-ink-soft">Booking dates</dt>
            <dd>
              {lastDate && firstDate !== lastDate
                ? `${formatDate(firstDate)} – ${formatDate(lastDate)}`
                : formatDate(firstDate)}
            </dd>
          </>
        ) : null}
        <dt className="text-ink-soft">Time</dt>
        <dd>{time || "Not set"}</dd>
        <dt className="text-ink-soft">Venue</dt>
        <dd className="break-words">
          {fn?.map_url && /^https?:\/\//i.test(fn.map_url) ? (
            <a href={fn.map_url} target="_blank" rel="noopener noreferrer" className="underline">
              {entry.venue ?? "Open venue map"}
            </a>
          ) : (
            (entry.venue ?? "Not set")
          )}
        </dd>
      </dl>
      {query.isPending ? (
        <p className="text-ink-soft text-caption" role="status">
          Loading booking details…
        </p>
      ) : null}
      {query.isError ? (
        <div className="flex flex-wrap items-center gap-x-2 text-sm">
          <p className="text-ink-soft" role="status">
            Extra booking details unavailable.
          </p>
          <Button size="sm" variant="ghost" onClick={() => void query.refetch()}>
            Retry
          </Button>
        </div>
      ) : null}
      {hasMoney ? (
        <dl className="bg-surface-sunken grid grid-cols-3 gap-2 rounded-lg px-2.5 py-2 text-sm">
          <div>
            <dt className="text-ink-soft text-caption">
              {booking.status === "quoted" ? "Estimate" : "Booked"}
            </dt>
            <dd className="font-semibold break-words tabular-nums">
              {formatPaise(booking.total_amount_paise)}
            </dd>
          </div>
          <div>
            <dt className="text-ink-soft text-caption">Received</dt>
            <dd className="font-semibold break-words tabular-nums">{formatPaise(booking.paid_paise)}</dd>
          </div>
          <div>
            <dt className="text-ink-soft text-caption">Balance</dt>
            <dd
              className={cn(
                "font-semibold break-words tabular-nums",
                (booking.balance_paise ?? 0) > 0 && "text-warning",
              )}
            >
              {formatPaise(booking.balance_paise)}
            </dd>
          </div>
        </dl>
      ) : null}
      <div className="border-line flex flex-wrap gap-1.5 border-t pt-2.5">
        <Link href={bookingHref} className={buttonVariants({ variant: "outline", size: "sm" })}>
          Open booking
        </Link>
        {canEdit && fn ? (
          <Button size="sm" variant="ghost" onClick={() => setEdit("function")}>
            Edit event
          </Button>
        ) : null}
        {hasMoney ? (
          <Link
            href={`${bookingHref}?tab=money`}
            className={buttonVariants({ variant: "ghost", size: "sm" })}
          >
            Payments
          </Link>
        ) : null}
      </div>
    </div>
  );

  const detailTabs = (
    <Tabs defaultValue="contacts">
      <TabsList aria-label={`Details for ${entry.function_name}`}>
        <TabsTrigger value="contacts">Contacts</TabsTrigger>
        <TabsTrigger value="notes">Crew &amp; notes</TabsTrigger>
      </TabsList>
      <TabsContent value="contacts" className="space-y-2 pt-2 text-sm">
        {booking?.bride_name || booking?.groom_name ? (
          <p className="font-medium break-words">
            {[booking.bride_name, booking.groom_name].filter(Boolean).join(" & ")}
          </p>
        ) : null}
        {query.isPending ? (
          <p className="text-ink-soft" role="status">
            Loading contacts…
          </p>
        ) : query.isError ? (
          <p className="text-ink-soft">Contact details unavailable.</p>
        ) : !phones.length && !booking?.client.email && !booking?.contacts.length ? (
          <p className="text-ink-soft">No contact details available.</p>
        ) : null}
        {phones.map((phone) => (
          <a key={phone} className="block underline" href={`tel:${phone}`}>
            {phone}
          </a>
        ))}
        {booking?.client.email ? (
          <a className="block break-all underline" href={`mailto:${booking?.client.email}`}>
            {booking?.client.email}
          </a>
        ) : null}
        {booking?.contacts.map((contact) => (
          <a key={contact.id} className="block break-words underline" href={`tel:${contact.phone}`}>
            {contact.name}
            {contact.relation ? ` · ${contact.relation}` : ""} · {contact.phone}
          </a>
        ))}
        {canEdit && booking ? (
          <Button size="sm" variant="outline" onClick={() => setEdit("contacts")}>
            Edit contacts
          </Button>
        ) : null}
      </TabsContent>
      <TabsContent value="notes" className="space-y-2 pt-2 text-sm">
        <dl className="space-y-1 break-words">
          <dt className="font-medium">Crew &amp; team</dt>
          <dd>{[...new Set([...entry.crew, ...entry.staff])].join(", ") || "None assigned"}</dd>
          {fn?.notes ? (
            <>
              <dt className="font-medium">Event notes</dt>
              <dd className="whitespace-pre-line">{fn.notes}</dd>
            </>
          ) : null}
          {booking?.notes ? (
            <>
              <dt className="font-medium">Booking notes</dt>
              <dd className="whitespace-pre-line">{booking?.notes}</dd>
            </>
          ) : null}
        </dl>
        {booking?.missing?.length ? (
          <ul className="list-disc pl-4">
            {booking.missing.map((item) => (
              <li key={item.key}>{item.message}</li>
            ))}
          </ul>
        ) : null}
        {canEdit && booking ? (
          <Button size="sm" variant="outline" onClick={() => setEdit("booking")}>
            Edit booking
          </Button>
        ) : null}
      </TabsContent>
    </Tabs>
  );

  return (
    <article
      aria-label={`${entry.function_name} · ${entry.order_title}`}
      className={cn(
        "border-line bg-surface shadow-card min-w-0 space-y-3 rounded-xl border p-3 sm:p-4",
        highlighted && "border-burgundy",
      )}
    >
      <div>
        <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <h3 className="text-ink text-base font-semibold break-words">{entry.function_name}</h3>
          <div className="flex flex-wrap items-center gap-1">
            {status ? (
              <Badge variant={booking?.status === "completed" ? "success" : "neutral"}>{status}</Badge>
            ) : null}
            {entry.tentative ? <Badge variant="warning">Tentative</Badge> : null}
          </div>
        </div>
        <p className="text-ink-soft text-sm break-words">
          {entry.order_title}
          {booking?.number ? ` · ${booking.number}` : ""}
        </p>
      </div>
      {overview}
      <details className="border-line border-t pt-1">
        <summary className="text-ink-soft hover:text-ink cursor-pointer px-1 py-2 text-sm font-medium">
          Contacts, crew &amp; notes
        </summary>
        <div className="pt-1">{detailTabs}</div>
      </details>
      {edit === "function" && fn && booking ? (
        <FunctionDialog
          orderId={booking.id}
          fn={fn}
          open
          onOpenChange={(open) => {
            if (!open) setEdit(null);
          }}
        />
      ) : null}
      {edit === "booking" && booking ? (
        <BookingDetailsDialog
          booking={booking}
          open
          onOpenChange={(open) => {
            if (!open) setEdit(null);
          }}
        />
      ) : null}
      {edit === "contacts" && booking ? (
        <ContactsDialog
          booking={booking}
          open
          onOpenChange={(open) => {
            if (!open) setEdit(null);
          }}
        />
      ) : null}
    </article>
  );
}

/** Everything on one day: functions with their people, then payments, tasks and deadlines. */
function DayPanel({
  date,
  entries,
  items,
  selected,
  onClose,
}: {
  date: string | null;
  entries: S["CalendarEntry"][];
  items: S["CalendarItem"][];
  selected: string | null;
  onClose: () => void;
}) {
  const panel = useRef<HTMLElement>(null);
  useEffect(() => {
    if (date && !window.matchMedia("(min-width: 80rem)").matches) {
      panel.current?.scrollIntoView({ block: "nearest" });
    }
  }, [date]);
  if (!date) return null;
  return (
    <aside
      ref={panel}
      aria-labelledby="calendar-day-title"
      className="border-line bg-surface-sunken min-w-0 self-start rounded-xl border xl:sticky xl:top-4"
    >
      <header className="border-line bg-surface flex items-center justify-between gap-3 rounded-t-xl border-b px-4 py-3">
        <div>
          <h2 id="calendar-day-title" className="text-ink text-base font-semibold">
            Events for {formatDate(date)}
          </h2>
          <p className="text-ink-soft text-sm" aria-live="polite">
            {entries.length === 1 ? "1 function" : `${entries.length} functions`}
            {items.length > 0 ? `, ${items.length} other ${items.length === 1 ? "item" : "items"}` : ""}
          </p>
        </div>
        <Button variant="ghost" size="icon" aria-label="Close day details" onClick={onClose}>
          <X className="size-4" aria-hidden />
        </Button>
      </header>
      <div className="space-y-3 p-3 sm:p-4">
        <ClashMarker entries={entries} wrap />
        {entries.length === 0 && items.length === 0 ? (
          <p className="border-line bg-surface text-ink-soft rounded-lg border p-4 text-sm">Nothing on this day.</p>
        ) : null}
        {entries.length ? (
          <ul className="space-y-3" aria-label="Bookings for this day">
            {entries.map((entry) => (
              <li key={entry.function_id}>
                <CalendarEventCard
                  entry={entry}
                  highlighted={entry.function_id === selected}
                />
              </li>
            ))}
          </ul>
        ) : null}
        {items.length > 0 ? (
          <details
            className="border-line bg-surface rounded-lg border px-3 py-2"
            open={entries.length === 0 || undefined}
          >
            <summary className="text-ink cursor-pointer px-1 text-sm font-medium">
              Also due ({items.length})
            </summary>
            {items.map((item, i) => (
              <LayerLine key={`${item.kind}-${item.title}-${i}`} item={item} />
            ))}
          </details>
        ) : null}
      </div>
    </aside>
  );
}

export default function CalendarPage() {
  const can = useCan();
  const now = new Date();
  const [cursor, setCursor] = useState({ year: now.getFullYear(), month: now.getMonth() });
  const [view, setView] = useState<"month" | "list">("month");
  const [off, setOff] = useState<Set<Layer>>(new Set());
  const [openDay, setOpenDay] = useState<string | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<string | null>(null);
  function openDate(date: string, entries: S["CalendarEntry"][], event?: string) {
    setOpenDay(date);
    setSelectedEvent(event ?? (entries.length === 1 ? entries[0].function_id : null));
  }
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
                  onClick={() => openDate(date, entries)}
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
                        <button
                          type="button"
                          onClick={() => openDate(date, entries, e.function_id)}
                          className="text-ink text-left font-medium after:absolute after:inset-0"
                        >
                          {e.function_name}: {e.order_title}
                        </button>{" "}
                        {e.tentative ? <Badge variant="warning">Tentative</Badge> : null}
                        <p className="text-ink-soft text-sm">
                          {[formatTime(e.start_time), e.venue, e.crew.join(", ")]
                            .filter(Boolean)
                            .join(" Â· ") || "Time and venue not set"}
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

        <div
          className={cn("grid min-w-0 gap-4", openDay && "xl:grid-cols-[minmax(0,1fr)_minmax(18rem,23rem)]")}
        >
          <div className="min-w-0">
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
                        className={cn(
                          "relative min-h-[clamp(4rem,11vh,7rem)] min-w-0 space-y-1 p-1.5",
                          openDay === iso && "ring-burgundy ring-2 ring-inset",
                          thisMonth ? "bg-surface" : "bg-paper",
                        )}
                      >
                        <div className="flex items-center justify-between gap-1">
                          <button
                            type="button"
                            onClick={() => openDate(iso, entries)}
                            aria-label={formatDate(iso)}
                            aria-expanded={openDay === iso}
                            className={cn(
                              "font-display inline-flex h-6 min-w-6 items-center justify-center rounded-full px-1 text-lg leading-none after:absolute after:inset-0",
                              thisMonth ? "text-ink" : "text-ink-muted",
                              isToday && "bg-champagne-subtle text-champagne-deep font-semibold",
                            )}
                          >
                            {day.getDate()}
                            {isToday ? <span className="sr-only"> (today)</span> : null}
                          </button>
                          {count > 0 ? (
                            <button
                              type="button"
                              onClick={() => openDate(iso, entries)}
                              className="bg-surface-sunken text-ink hover:bg-line text-caption relative rounded-full px-2 py-0.5 tabular-nums"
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
                              <FunctionChip e={e} onSelect={() => openDate(iso, entries, e.function_id)} />
                            </li>
                          ))}
                        </ul>
                        {more > 0 ? (
                          <button
                            type="button"
                            onClick={() => openDate(iso, entries)}
                            className="text-ink-soft hover:text-ink text-caption relative px-1"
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
                            onClick={() => openDate(iso, entries)}
                            className="text-ink-soft hover:text-ink text-caption relative px-1"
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
            selected={selectedEvent}
            onClose={() => setOpenDay(null)}
          />
        </div>
      </div>
    </PageContainer>
  );
}
