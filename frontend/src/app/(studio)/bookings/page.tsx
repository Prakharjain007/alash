"use client";

import { ArrowUpRight, CalendarDays, Layers } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { RecordList, ViewToggle, type RecordView } from "@/components/shared/record-view";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { QuickGallery } from "@/features/bookings/quick-gallery";
import { useCan } from "@/features/auth/me-context";
import { STATUS_LABEL, StatusBadge } from "@/features/bookings/parts";
import { useBookingList, useBookingTotals } from "@/features/bookings/api";
import { useCrew, type S } from "@/features/studio-data";
import { formatDate, formatDisplayName, formatPaise } from "@/lib/format";

const PAGE = 25;

export default function BookingsPage() {
  const can = useCan();
  const [view, setView] = useState<RecordView>("cards");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<S["OrderStatus"] | "">("");
  const [crewId, setCrewId] = useState("");
  const [offset, setOffset] = useState(0);
  const filters = { q, status: status || undefined, crew_id: crewId || undefined };
  const query = useBookingList({ ...filters, offset });
  const totals = useBookingTotals(filters);
  const crew = useCrew(false, can("crew.read"));
  const showMoney = can("finance.read");
  const filtered = q !== "" || status !== "" || crewId !== "";
  const newBooking = can("bookings.write") ? (
    <>
      <QuickGallery />
      <Link href="/bookings/new" className={buttonVariants()}>
        New booking
      </Link>
    </>
  ) : null;

  return (
    <PageContainer>
      <PageHeader
        assistant={{ area: "bookings" }}
        title="Bookings"
        description={
          can("bookings.read_all")
            ? "Every wedding and event, with its dates and status."
            : "Bookings you're assigned to."
        }
        actions={
          <>
            <ViewToggle label="Bookings view" view={view} onChange={setView} />
            {newBooking}
          </>
        }
      />

      <div className="space-y-4">
        <div
          role="group"
          aria-label="Booking filters"
          className="border-line bg-surface flex flex-wrap items-center gap-2 rounded-xl border p-3"
        >
          <Input
            type="search"
            aria-label="Search bookings"
            placeholder="Search by name, number or client"
            className="w-full sm:max-w-xs"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setOffset(0);
            }}
          />
          <NativeSelect
            aria-label="Filter by status"
            className="w-44"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value as S["OrderStatus"] | "");
              setOffset(0);
            }}
          >
            <option value="">All stages</option>
            {(Object.keys(STATUS_LABEL) as S["OrderStatus"][]).map((value) => (
              <option key={value} value={value}>
                {STATUS_LABEL[value]}
              </option>
            ))}
          </NativeSelect>
          {crew.data && crew.data.length > 0 ? (
            <NativeSelect
              aria-label="Filter by crew"
              className="w-48"
              value={crewId}
              onChange={(e) => {
                setCrewId(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">All crew</option>
              {crew.data.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </NativeSelect>
          ) : null}
        </div>

        {totals.data && totals.data.count > 0 ? (
          <section aria-labelledby="booking-totals">
            <h2 id="booking-totals" className="sr-only">
              Totals for these bookings
            </h2>
            <StatGroup variant="strip" columns={showMoney ? 4 : undefined}>
              <Stat label="Bookings" value={totals.data.count} />
              {totals.data.total_amount_paise !== null ? (
                <>
                  <Stat
                    label="Total value"
                    value={formatPaise(totals.data.total_amount_paise)}
                    hint={status ? undefined : "Cancelled and declined left out"}
                  />
                  <Stat label="Received" value={formatPaise(totals.data.received_paise)} tone="success" />
                  <Stat
                    label="Balance"
                    value={formatPaise(totals.data.balance_paise)}
                    tone={(totals.data.balance_paise ?? 0) > 0 ? "warning" : "default"}
                  />
                </>
              ) : null}
            </StatGroup>
          </section>
        ) : null}

        {query.isPending ? <RowsSkeleton /> : null}
        {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}
        {query.data && query.data.items.length === 0 ? (
          filtered ? (
            <EmptyState title="No bookings match" body="Try another name or clear the filters." />
          ) : (
            <EmptyState
              title="No bookings yet"
              body={
                can("bookings.write")
                  ? "Add your first wedding with its functions, crew and contacts."
                  : "You'll see bookings here once you're assigned to a function."
              }
              action={newBooking ?? undefined}
            />
          )
        ) : null}
        {query.data && query.data.items.length > 0 ? (
          <>
            <RecordList label="Bookings" view={view}>
              {query.data.items.map((b) => (
                <li
                  key={b.id}
                  className="hover:bg-surface-sunken/30 group-data-[view=cards]/records:hover-lift relative min-w-0 group-data-[view=list]/records:grid group-data-[view=list]/records:gap-3 group-data-[view=list]/records:md:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)] group-data-[view=list]/records:md:items-center"
                >
                  <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
                    <div className="min-w-0">
                      <h2 className="text-ink font-sans text-base font-bold wrap-anywhere">
                        <Link
                          href={`/bookings/${b.id}`}
                          className="focus-visible:text-burgundy inline-flex items-start gap-1.5 underline-offset-4 after:absolute after:inset-0 hover:underline"
                        >
                          <span>{formatDisplayName(b.title)}</span>
                          <ArrowUpRight className="text-burgundy mt-0.5 size-4 shrink-0" aria-hidden />
                        </Link>
                      </h2>
                      <p className="text-ink-soft mt-1 text-sm wrap-anywhere">
                        {b.number} · {formatDisplayName(b.client_name)}
                      </p>
                    </div>
                    <StatusBadge status={b.status} />
                  </div>
                  <dl className="bg-paper mt-3 grid grid-cols-2 gap-x-3 gap-y-2 rounded-lg p-3 text-sm group-data-[view=list]/records:mt-0 group-data-[view=list]/records:md:grid-cols-[minmax(0,1.7fr)_minmax(0,.7fr)_minmax(0,1fr)] group-data-[view=list]/records:md:bg-transparent group-data-[view=list]/records:md:py-0">
                    <div className="col-span-2 min-w-0 group-data-[view=list]/records:md:col-span-1">
                      <dt className="text-ink-soft text-caption flex items-center gap-1.5">
                        <CalendarDays className="text-burgundy size-3.5" aria-hidden /> Event dates
                      </dt>
                      <dd className="text-ink font-bold wrap-anywhere tabular-nums">
                        {!b.first_date
                          ? "No date yet"
                          : !b.last_date || b.first_date === b.last_date
                            ? formatDate(b.first_date)
                            : `${formatDate(b.first_date)} to ${formatDate(b.last_date)}`}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-ink-soft text-caption flex items-center gap-1.5">
                        <Layers className="text-burgundy size-3.5" aria-hidden /> Functions
                      </dt>
                      <dd className="text-ink font-bold wrap-anywhere tabular-nums">{b.function_count}</dd>
                    </div>
                    {showMoney ? (
                      <div>
                        <dt className="text-ink-soft text-caption">Total</dt>
                        <dd className="text-ink font-bold wrap-anywhere tabular-nums">
                          {formatPaise(b.total_amount_paise)}
                        </dd>
                      </div>
                    ) : null}
                  </dl>
                </li>
              ))}
            </RecordList>
            {query.data.total > PAGE ? (
              <nav aria-label="Pages" className="text-ink-soft flex items-center justify-between text-sm">
                <span>
                  {offset + 1} to {Math.min(offset + PAGE, query.data.total)} of {query.data.total}
                </span>
                <span className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={offset === 0}
                    onClick={() => setOffset(offset - PAGE)}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={offset + PAGE >= query.data.total}
                    onClick={() => setOffset(offset + PAGE)}
                  >
                    Next
                  </Button>
                </span>
              </nav>
            ) : null}
          </>
        ) : null}
      </div>
    </PageContainer>
  );
}
