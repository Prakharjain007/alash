"use client";

import Link from "next/link";
import { useState } from "react";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { QuickGallery } from "@/features/bookings/quick-gallery";
import { useCan } from "@/features/auth/me-context";
import { STATUS_LABEL, StatusBadge } from "@/features/bookings/parts";
import { useBookings, type S } from "@/features/studio-data";
import { formatDate, formatPaise } from "@/lib/format";

const PAGE = 25;

/** Lines the first and last columns up with the panel's padding. */

export default function BookingsPage() {
  const can = useCan();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<S["OrderStatus"] | "">("");
  const [offset, setOffset] = useState(0);
  const query = useBookings({ q, status: status || undefined, offset });
  const showMoney = can("finance.read");
  const filtered = q !== "" || status !== "";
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
        <div className="flex flex-wrap gap-2">
          <Input
            type="search"
            aria-label="Search bookings"
            placeholder="Search by booking or client name"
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
        </div>

        {query.isPending ? <RowsSkeleton /> : null}
        {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}
        {query.data && query.data.items.length === 0 ? (
          filtered ? (
            <EmptyState title="No bookings match" body="Try another name or clear the status filter." />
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
            <Panel flush>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Booking</TableHead>
                    <TableHead>Dates</TableHead>
                    <TableHead className="text-right">Functions</TableHead>
                    {showMoney ? <TableHead className="text-right">Total</TableHead> : null}
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {query.data.items.map((b) => (
                    <TableRow key={b.id} className="hover:bg-surface-sunken relative">
                      <TableCell>
                        <Link
                          href={`/bookings/${b.id}`}
                          className="text-ink font-medium after:absolute after:inset-0"
                        >
                          {b.title}
                        </Link>
                        <p className="text-ink-soft text-sm">{b.client_name}</p>
                      </TableCell>
                      <TableCell className="text-ink text-base whitespace-nowrap tabular-nums">
                        {b.first_date === b.last_date
                          ? formatDate(b.first_date)
                          : `${formatDate(b.first_date)} to ${formatDate(b.last_date)}`}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">{b.function_count}</TableCell>
                      {showMoney ? (
                        <TableCell className="text-ink text-right text-base tabular-nums">
                          {formatPaise(b.total_amount_paise)}
                        </TableCell>
                      ) : null}
                      <TableCell>
                        <StatusBadge status={b.status} />
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Panel>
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
