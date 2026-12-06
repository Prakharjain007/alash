"use client";

import Link from "next/link";
import { useState } from "react";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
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
import { formatDate, formatPaise } from "@/lib/format";

const PAGE = 25;

/** Lines the first and last columns up with the panel's padding. */

export default function BookingsPage() {
  const can = useCan();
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
        title="Bookings"
        description={
          can("bookings.read_all")
            ? "Every wedding and event, with its dates and status."
            : "Bookings you're assigned to."
        }
        actions={newBooking}
      />

      <div className="space-y-4">
        <div role="group" aria-label="Booking filters" className="border-line bg-surface flex flex-wrap items-center gap-2 rounded-xl border p-3">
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
            <ul aria-label="Bookings" className="grid gap-3 xl:grid-cols-2">
              {query.data.items.map((b) => (
                <li key={b.id} className="min-w-0">
                  <Panel className="flex h-full flex-col gap-4">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h2 className="text-ink text-base font-semibold wrap-anywhere">
                          <Link href={`/bookings/${b.id}`} className="text-champagne-deep underline decoration-line-strong underline-offset-4 hover:decoration-current">
                            {b.title}
                          </Link>
                        </h2>
                        <p className="text-ink-soft mt-1 text-sm wrap-anywhere">{b.number} · {b.client_name}</p>
                      </div>
                      <StatusBadge status={b.status} />
                    </div>
                    <dl className="bg-surface-sunken mt-auto grid grid-cols-2 gap-3 rounded-lg p-3 text-sm">
                      <div className="col-span-2 min-w-0">
                        <dt className="text-ink-muted text-caption">Dates</dt>
                        <dd className="font-medium tabular-nums">
                          {b.first_date === b.last_date
                            ? formatDate(b.first_date)
                            : `${formatDate(b.first_date)} to ${formatDate(b.last_date)}`}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-ink-muted text-caption">Functions</dt>
                        <dd className="font-medium tabular-nums">{b.function_count}</dd>
                      </div>
                      {showMoney ? (
                        <div className="min-w-0">
                          <dt className="text-ink-muted text-caption">Total</dt>
                          <dd className="font-medium wrap-anywhere tabular-nums">{formatPaise(b.total_amount_paise)}</dd>
                        </div>
                      ) : null}
                    </dl>
                  </Panel>
                </li>
              ))}
            </ul>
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
