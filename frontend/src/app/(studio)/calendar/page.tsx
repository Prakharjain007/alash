"use client";

import {
  AlertTriangle,
  ArrowUpRight,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock,
  List as ListIcon,
  MapPin,
  Pencil,
  UserRound,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { EmptyState, ErrorState } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useCan } from "@/features/auth/me-context";
import { BookingDetailsDialog, ContactsDialog } from "@/features/bookings/booking-edit-dialogs";
import { FunctionDialog } from "@/features/bookings/function-dialog";
import { useBooking, useCalendar, useCalendarLayers, type S } from "@/features/studio-data";
import { formatDate, formatDisplayName, formatPaise, formatTime, toIsoDate } from "@/lib/format";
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
  // Several functions of one wedding on a day (Haldi, then Mehendi) are one job, not a clash.
  const bookings = new Map<string, Set<string>>();
  for (const e of entries)
    for (const name of new Set([...e.crew, ...e.staff]))
      bookings.set(name, (bookings.get(name) ?? new Set()).add(e.order_id));
  return [...bookings.entries()].filter(([, orders]) => orders.size > 1).map(([name]) => name);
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
  if (item.order_id) return `/bookings/${item.order_id}?tab=selection`;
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
              .join(" · ")}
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
      title={`${e.function_name}: ${formatDisplayName(e.order_title)}${e.tentative ? " (tentative, a query)" : ""}`}
      aria-label={`${e.function_name}${e.tentative ? " (tentative)" : ""}: ${formatDisplayName(e.order_title)}`}
      className={cn(
        "text-caption relative block w-full rounded-md px-1.5 py-1 text-left leading-tight",
        e.tentative
          ? "border-warning/60 bg-warning-subtle text-ink hover:bg-warning-subtle/70 border border-dashed"
          : "bg-oxblood text-paper hover:bg-oxblood-hover",
      )}
    >
      {/* One line each (function, then wedding) so every day cell keeps the same height. */}
      <span className="block truncate font-medium">{e.function_name}</span>
      <span className={cn("block truncate", e.tentative ? "text-ink-soft" : "text-paper/75")}>
        {formatDisplayName(e.order_title)}
      </span>
    </button>
  );
}

function CalendarEventCard({ entry }: { entry: S["CalendarEntry"] }) {
  const query = useBooking(entry.order_id);
  const can = useCan();
  const [edit, setEdit] = useState<"function" | "booking" | "contacts" | null>(null);
  const booking = query.data;
  const fn = booking?.functions.find((f) => f.id === entry.function_id);
  // Every number with the person it belongs to (owner request 2026-12-11: names, not bare numbers).
  const phones = [
    { phone: booking?.client.phone, name: booking?.client.full_name, role: "Client" },
    { phone: booking?.couple_phone, name: booking?.bride_name, role: "Couple" },
    { phone: booking?.couple_phone_2, name: booking?.groom_name, role: "Other partner" },
  ].filter(
    (c, i, all): c is { phone: string; name: string | null | undefined; role: string } =>
      !!c.phone && all.findIndex((x) => x.phone === c.phone) === i,
  );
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
      <dl className="bg-paper grid grid-cols-[auto_minmax(0,1fr)] gap-x-2 gap-y-1 rounded-lg p-2.5 text-sm">
        <dt className="text-ink-soft flex items-start gap-1.5 font-medium">
          <UserRound className="text-burgundy mt-0.5 size-4 shrink-0" aria-hidden />
          Client
        </dt>
        <dd className="line-clamp-2 font-medium wrap-anywhere" title={formatDisplayName(entry.client_name)}>
          {formatDisplayName(entry.client_name)}
        </dd>
        {booking ? (
          <>
            <dt className="text-ink-soft flex items-start gap-1.5 font-medium">
              <CalendarDays className="text-burgundy mt-0.5 size-4 shrink-0" aria-hidden />
              Booking dates
            </dt>
            <dd>
              {lastDate && firstDate !== lastDate
                ? `${formatDate(firstDate)} – ${formatDate(lastDate)}`
                : formatDate(firstDate)}
            </dd>
          </>
        ) : null}
        <dt className="text-ink-soft flex items-start gap-1.5 font-medium">
          <Clock className="text-burgundy mt-0.5 size-4 shrink-0" aria-hidden />
          Time
        </dt>
        <dd>{time || "Not set"}</dd>
        <dt className="text-ink-soft flex items-start gap-1.5 font-medium">
          <MapPin className="text-burgundy mt-0.5 size-4 shrink-0" aria-hidden />
          Venue
        </dt>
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
        <dl className="bg-champagne-subtle divide-line-strong grid grid-cols-3 divide-x rounded-lg py-2.5 text-sm [&>div]:min-w-0 [&>div]:px-2.5">
          <div>
            <dt className="text-ink-soft text-caption">
              {booking.status === "quoted" ? "Estimate" : "Booked"}
            </dt>
            <dd className="font-bold wrap-anywhere tabular-nums">
              {formatPaise(booking.total_amount_paise)}
            </dd>
          </div>
          <div>
            <dt className="text-ink-soft text-caption">Received</dt>
            <dd className="font-bold wrap-anywhere tabular-nums">{formatPaise(booking.paid_paise)}</dd>
          </div>
          <div>
            <dt className="text-ink-soft text-caption">Balance</dt>
            <dd
              className={cn(
                "font-bold wrap-anywhere tabular-nums",
                (booking.balance_paise ?? 0) > 0 && "text-warning",
              )}
            >
              {formatPaise(booking.balance_paise)}
            </dd>
          </div>
        </dl>
      ) : null}
      <div className="border-line flex flex-wrap gap-1.5 border-t pt-2">
        <Link href={bookingHref} className={buttonVariants({ size: "sm" })}>
          <ArrowUpRight aria-hidden />
          Open booking
        </Link>
        {canEdit && fn ? (
          <Button size="sm" variant="outline" onClick={() => setEdit("function")}>
            <Pencil aria-hidden />
            Edit event
          </Button>
        ) : null}
        {hasMoney ? (
          <Link
            href={`${bookingHref}?tab=money`}
            className={buttonVariants({ variant: "ghost", size: "sm" })}
          >
            <Wallet aria-hidden />
            Payments
          </Link>
        ) : null}
      </div>
    </div>
  );

  const detailTabs = (
    <Tabs defaultValue="overview">
      <TabsList
        aria-label={`Details for ${entry.function_name}`}
        className="grid w-full grid-cols-3 gap-0.5 group-data-horizontal/tabs:h-auto"
      >
        <TabsTrigger value="overview" className="h-auto min-h-9 px-1 text-xs whitespace-normal">
          Overview
        </TabsTrigger>
        <TabsTrigger value="contacts" className="h-auto min-h-9 px-1 text-xs whitespace-normal">
          Contacts
        </TabsTrigger>
        <TabsTrigger value="notes" className="h-auto min-h-9 px-1 text-xs whitespace-normal">
          Crew &amp; notes
        </TabsTrigger>
      </TabsList>
      <TabsContent value="overview">{overview}</TabsContent>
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
        {phones.map((c) => (
          <a key={c.phone} className="block break-words" href={`tel:${c.phone}`}>
            <span className="text-ink font-semibold">{c.name?.trim() || c.role}</span>
            {c.name?.trim() ? <span className="text-ink-soft"> · {c.role}</span> : null}
            <span className="text-burgundy block tabular-nums underline">{c.phone}</span>
          </a>
        ))}
        {booking?.client.email ? (
          <a className="block break-all underline" href={`mailto:${booking?.client.email}`}>
            {booking?.client.email}
          </a>
        ) : null}
        {booking?.contacts.map((contact) => (
          <a key={contact.id} className="block break-words" href={`tel:${contact.phone}`}>
            <span className="text-ink font-semibold">{contact.name}</span>
            {contact.relation ? <span className="text-ink-soft"> · {contact.relation}</span> : null}
            <span className="text-burgundy block tabular-nums underline">{contact.phone}</span>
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
      aria-label={`${entry.function_name} · ${formatDisplayName(entry.order_title)}`}
      className="border-line bg-surface shadow-card min-w-0 space-y-2 rounded-xl border p-3"
    >
      <div>
        <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <h3 className="text-ink text-base font-bold wrap-anywhere">{entry.function_name}</h3>
          <div className="flex flex-wrap items-center gap-1">
            {status ? (
              <Badge variant={booking?.status === "completed" ? "success" : "neutral"}>{status}</Badge>
            ) : null}
            {entry.tentative ? <Badge variant="warning">Tentative</Badge> : null}
          </div>
        </div>
        <p className="text-ink-soft line-clamp-2 text-sm wrap-anywhere">
          {formatDisplayName(entry.order_title)}
          {booking?.number ? ` · ${booking.number}` : ""}
        </p>
      </div>
      {detailTabs}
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
  onSelect,
  onClear,
  loading,
  unavailable,
}: {
  date: string | null;
  entries: S["CalendarEntry"][];
  items: S["CalendarItem"][];
  selected: string | null;
  onSelect: (id: string | null) => void;
  onClear: () => void;
  loading: boolean;
  unavailable: boolean;
}) {
  const panel = useRef<HTMLElement>(null);
  const [summaryPage, setSummaryPage] = useState(0);
  const event = entries.length === 1 ? entries[0] : entries.find((entry) => entry.function_id === selected);
  const pageCount = Math.ceil(entries.length / 3);
  const currentPage = Math.min(summaryPage, Math.max(0, pageCount - 1));
  const summaries = entries.slice(currentPage * 3, (currentPage + 1) * 3);
  useEffect(() => {
    if (date && !window.matchMedia("(min-width: 56.25rem)").matches) {
      panel.current?.scrollIntoView({ block: "nearest" });
    }
  }, [date]);
  return (
    <aside
      ref={panel}
      aria-labelledby="calendar-day-title"
      className={cn(
        "border-line bg-surface-sunken shadow-card min-w-0 self-start overflow-hidden rounded-2xl border min-[900px]:sticky min-[900px]:top-4",
        // Stacked under the list on narrow screens, the empty panel only adds noise until a day is picked.
        !date && "max-[899px]:hidden",
      )}
    >
      <header className="bg-oxblood text-paper flex items-center justify-between gap-3 px-4 py-3">
        <div className="flex min-w-0 items-center gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-white/15">
            <CalendarDays className="size-5" aria-hidden />
          </span>
          <div>
            <h2 id="calendar-day-title" className="font-sans text-base font-bold">
              {date ? `Events for ${formatDate(date)}` : "Day schedule"}
            </h2>
            {date && !loading && !unavailable ? (
              <p className="text-paper/85 text-sm" aria-live="polite">
                {entries.length === 1 ? "1 function" : `${entries.length} functions`}
                {items.length > 0 ? `, ${items.length} other ${items.length === 1 ? "item" : "items"}` : ""}
              </p>
            ) : null}
          </div>
        </div>
        {date ? (
          <Button
            variant="ghost"
            size="sm"
            className="text-paper shrink-0 hover:bg-white/15 hover:text-white"
            onClick={event && entries.length > 1 ? () => onSelect(null) : onClear}
          >
            {event && entries.length > 1 ? "All events" : "Clear date"}
          </Button>
        ) : null}
      </header>
      <div className="space-y-2 p-2.5 sm:p-3">
        <ClashMarker entries={entries} wrap />
        {loading ? (
          <p role="status" className="text-ink-soft bg-surface rounded-xl p-4 text-sm">
            Loading day schedule…
          </p>
        ) : !date || (entries.length === 0 && items.length === 0) ? (
          <div className="border-line bg-surface space-y-1 rounded-xl border p-4">
            <p className="text-ink font-bold">
              {!date ? "Select a date" : unavailable ? "Schedule unavailable" : "Nothing scheduled"}
            </p>
            <p className="text-ink-soft text-sm">
              {!date
                ? "Pick a date or event to see its bookings and deadlines here."
                : unavailable
                  ? "Retry the calendar above to load this day."
                  : "There are no bookings or visible deadlines for this day."}
            </p>
          </div>
        ) : null}
        {event ? (
          <CalendarEventCard key={event.function_id} entry={event} />
        ) : entries.length > 1 ? (
          <>
            <ul className="space-y-2" aria-label="Events for this day">
              {summaries.map((entry) => (
                <li key={entry.function_id}>
                  <button
                    type="button"
                    className="border-line bg-surface hover:border-burgundy hover:bg-paper flex w-full min-w-0 items-center gap-2.5 rounded-xl border p-3 text-left transition-colors"
                    onClick={() => onSelect(entry.function_id)}
                  >
                    <span className="bg-rani-subtle text-rani-deep grid size-9 shrink-0 place-items-center rounded-lg">
                      <CalendarDays className="size-4" aria-hidden />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="text-ink block truncate text-sm font-bold">{entry.function_name}</span>
                      <span className="text-ink-soft block truncate text-xs">
                        {formatDisplayName(entry.order_title)}
                        {entry.start_time ? ` · ${formatTime(entry.start_time)}` : ""}
                      </span>
                    </span>
                    <ChevronRight className="text-burgundy size-4 shrink-0" aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
            {pageCount > 1 ? (
              <nav aria-label="Event pages" className="flex items-center justify-between gap-2 text-xs">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={currentPage === 0}
                  onClick={() => setSummaryPage(currentPage - 1)}
                >
                  Previous
                </Button>
                <span aria-live="polite">
                  {currentPage + 1} of {pageCount}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={currentPage + 1 >= pageCount}
                  onClick={() => setSummaryPage(currentPage + 1)}
                >
                  Next
                </Button>
              </nav>
            ) : null}
          </>
        ) : null}
        {items.length > 0 ? (
          <details
            className="border-line rounded-lg border px-2 py-1.5"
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
    setOpenDay(null);
    setSelectedEvent(null);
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
                      "font-display block text-2xl leading-none font-semibold tabular-nums",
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
                        <div className="flex items-start justify-between gap-2">
                          <button
                            type="button"
                            onClick={() => openDate(date, entries, e.function_id)}
                            className="text-ink min-w-0 text-left font-semibold wrap-anywhere after:absolute after:inset-0"
                          >
                            {e.function_name}
                            <span className="text-ink-soft block text-sm font-normal">
                              {formatDisplayName(e.order_title)}
                            </span>
                          </button>
                          {e.tentative ? <Badge variant="warning">Tentative</Badge> : null}
                        </div>
                        <p className="text-ink-muted text-caption mt-1 wrap-anywhere">
                          {[formatTime(e.start_time), e.venue].filter(Boolean).join(" · ") ||
                            "Time and venue not set"}
                          {e.crew.length > 0 ? (
                            <span className="hidden sm:inline"> · {e.crew.join(", ")}</span>
                          ) : null}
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
    <PageContainer className="space-y-4">
      <PageHeader
        assistant={{ area: "calendar" }}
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
                {(
                  [
                    ["month", "Month", CalendarDays, "Month grid: every function on its day"],
                    ["list", "List", ListIcon, "List: functions in date order with crew and venue"],
                  ] as const
                ).map(([value, name, Icon, tip]) => (
                  <Tooltip key={value}>
                    <TooltipTrigger
                      render={
                        <TabsTrigger value={value} aria-label={name} className="px-2.5">
                          <Icon className="size-4" aria-hidden />
                        </TabsTrigger>
                      }
                    />
                    <TooltipContent>{tip}</TooltipContent>
                  </Tooltip>
                ))}
              </TabsList>
            </Tabs>
            {!isThisMonth ? (
              <Button
                variant="outline"
                onClick={() => {
                  setCursor({ year: now.getFullYear(), month: now.getMonth() });
                  setOpenDay(null);
                  setSelectedEvent(null);
                }}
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
          <div
            className="-mx-4 flex items-center gap-1.5 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0 sm:pb-0"
            role="group"
            aria-label="Show on the calendar"
          >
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
                    "inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-1 text-sm whitespace-nowrap transition-colors",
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

        <div className="grid min-w-0 gap-4 min-[900px]:grid-cols-[minmax(0,1fr)_minmax(18.5rem,42%)] xl:grid-cols-[minmax(0,1fr)_minmax(19rem,24rem)]">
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
                    // A crowded day shows two functions and folds the rest into "+N more", so rows keep one height.
                    const shown = entries.slice(0, items.length > 0 ? 1 : 2);
                    const more = entries.length - shown.length;
                    return (
                      <div
                        key={iso}
                        className={cn(
                          "relative h-32 min-w-0 space-y-1 overflow-hidden p-1.5 xl:h-36",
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
                              "font-display inline-flex h-6 min-w-6 items-center justify-center rounded-full px-1 text-lg leading-none tabular-nums after:absolute after:inset-0",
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
                              className="bg-surface-sunken text-ink hover:bg-line text-caption relative rounded-full px-1.5 py-0.5 tabular-nums xl:px-2"
                              aria-label={`Open ${formatDate(iso)}: ${count} ${count === 1 ? "item" : "items"}`}
                            >
                              <span className="hidden xl:inline">All: </span>
                              {count}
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
                        {items.slice(0, 1).map((item, i) => (
                          <LayerLine key={`${item.kind}-${item.title}-${i}`} item={item} compact />
                        ))}
                        {items.length > 1 ? (
                          <button
                            type="button"
                            onClick={() => openDate(iso, entries)}
                            className="text-ink-soft hover:text-ink text-caption relative px-1"
                          >
                            +{items.length - 1} due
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
            key={openDay}
            date={openDay}
            entries={openDay ? (byDate.get(openDay) ?? []) : []}
            items={openDay ? (itemsByDate.get(openDay) ?? []) : []}
            selected={selectedEvent}
            onSelect={setSelectedEvent}
            loading={Boolean(openDay && query.isPending)}
            unavailable={Boolean(openDay && query.isError)}
            onClear={() => {
              setOpenDay(null);
              setSelectedEvent(null);
            }}
          />
        </div>
      </div>
    </PageContainer>
  );
}
