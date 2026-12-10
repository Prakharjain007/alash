"use client";

import Link from "next/link";
import { useState } from "react";

import { Panel, Section } from "@/components/layout/page";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useInvoices } from "@/features/billing/api";
import { useBillingRange, useRangePaging } from "@/features/billing/date-range";
import { Pager, PaymentStateBadge, TABLE_FIGURE } from "@/features/billing/parts";
import { formatDate, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

const PAGE = 25;

export default function InvoicesPage() {
  const [q, setQ] = useState("");
  const range = useBillingRange();
  const [offset, setOffset] = useRangePaging(range);
  const query = useInvoices({ q, offset, start: range.start, end: range.end });
  return (
    <Section tone="gold">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Input
          type="search"
          aria-label="Search invoices"
          placeholder="Search by number or client"
          className="max-w-sm"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setOffset(0);
          }}
        />
        <a
          href={`/api/v1/billing/exports/gst-register.xlsx?start=${range.start}&end=${range.end}`}
          download
          title={`Invoices issued in ${range.label.toLowerCase()}, one row per GST rate, for your accountant`}
          className={buttonVariants({ variant: "outline" })}
        >
          Download GST register
        </a>
      </div>
      {query.isPending ? <RowsSkeleton /> : null}
      {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}
      {query.data?.items.length === 0 ? (
        <EmptyState
          tone="gold"
          title={q ? "No invoices match" : "No invoices yet"}
          body={
            q
              ? "Try another invoice number or client name."
              : "Create an invoice for a booking or any client with New invoice."
          }
        />
      ) : null}
      {query.data && query.data.items.length > 0 ? (
        <>
          <Panel flush>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Number</TableHead>
                  <TableHead>Client</TableHead>
                  <TableHead>Date</TableHead>
                  <TableHead className="text-right">Total</TableHead>
                  <TableHead className="text-right">Received</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.items.map((inv) => (
                  <TableRow key={inv.id} className="relative">
                    <TableCell>
                      <Link
                        href={`/billing/invoices/${inv.id}`}
                        className="text-ink font-medium after:absolute after:inset-0"
                      >
                        {inv.number}
                      </Link>
                    </TableCell>
                    <TableCell>{inv.client_name}</TableCell>
                    <TableCell className="text-ink-soft">{formatDate(inv.issue_date)}</TableCell>
                    <TableCell className={cn(TABLE_FIGURE, "text-ink")}>
                      {formatPaise(inv.total_paise)}
                    </TableCell>
                    <TableCell className={cn(TABLE_FIGURE, "text-ink-soft")}>
                      {formatPaise(inv.paid_paise)}
                    </TableCell>
                    <TableCell>
                      <PaymentStateBadge state={inv.payment_state} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Panel>
          <Pager offset={offset} pageSize={PAGE} total={query.data.total} onChange={setOffset} />
        </>
      ) : null}
    </Section>
  );
}
