"use client";

import { ChartColumn, FileText, Hourglass, IndianRupee, Wallet } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";

import { Panel, Section } from "@/components/layout/page";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useInvoices, useSummary, useTrends } from "@/features/billing/api";
import { useBillingRange } from "@/features/billing/date-range";
import { PaymentStateBadge, TABLE_FIGURE } from "@/features/billing/parts";
import { formatDate, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

const MoneyByMonthChart = dynamic(
  () => import("@/components/shared/charts").then((m) => m.MoneyByMonthChart),
  { ssr: false, loading: () => <Skeleton className="h-72 w-full rounded-xl" /> },
);

export default function BillingOverview() {
  const range = useBillingRange();
  const summary = useSummary(range.start, range.end);
  const trends = useTrends(12);
  const recent = useInvoices({ offset: 0, start: range.start, end: range.end });
  const items = (recent.data?.items ?? []).slice(0, 8);

  return (
    <>
      <Section tone="gold">
        {summary.isError ? <ErrorState error={summary.error} onRetry={() => summary.refetch()} /> : null}
        {summary.data ? (
          <StatGroup>
            <Stat
              accent="gold"
              icon={FileText}
              label="Invoiced"
              value={formatPaise(summary.data.invoiced_paise)}
            />
            <Stat
              featured
              icon={IndianRupee}
              label="Received"
              value={formatPaise(summary.data.received_paise)}
            />
            <Stat
              accent="gold"
              icon={Wallet}
              label="Spent"
              value={formatPaise(summary.data.expenses_paise)}
            />
            <Stat
              accent="gold"
              icon={Hourglass}
              label="Still to collect"
              value={formatPaise(summary.data.outstanding_paise)}
              tone={summary.data.outstanding_paise > 0 ? "warning" : "default"}
            />
          </StatGroup>
        ) : summary.isPending ? (
          <Skeleton className="h-[5.25rem] w-full rounded-lg" />
        ) : null}
      </Section>

      <Section
        look="ruled"
        tone="gold"
        icon={ChartColumn}
        id="by-month"
        eyebrow="Last 12 months"
        title="Month by month"
        description="Received and invoiced as bars, spending as the line."
      >
        <Panel>
          {trends.isError ? <ErrorState error={trends.error} onRetry={() => trends.refetch()} /> : null}
          {trends.data ? (
            <MoneyByMonthChart data={trends.data} className="aspect-auto h-72 w-full" />
          ) : trends.isPending ? (
            <Skeleton className="h-72 w-full rounded-xl" />
          ) : null}
        </Panel>
      </Section>

      <Section
        look="ruled"
        tone="gold"
        icon={FileText}
        id="recent"
        title="Recent invoices"
        actions={
          items.length > 0 ? (
            <Link href="/billing/invoices" className={buttonVariants({ variant: "ghost" })}>
              All invoices
            </Link>
          ) : null
        }
      >
        {recent.isPending ? <RowsSkeleton rows={4} /> : null}
        {recent.isError ? <ErrorState error={recent.error} onRetry={() => recent.refetch()} /> : null}
        {recent.data && items.length === 0 ? (
          <EmptyState
            tone="gold"
            title="No invoices yet"
            body="Create an invoice for a booking or any client with New invoice. Payments and balances show up here as they come in."
          />
        ) : null}
        {items.length > 0 ? (
          <Panel flush>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Number</TableHead>
                  <TableHead>Client</TableHead>
                  <TableHead>Date</TableHead>
                  <TableHead className="text-right">Total</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {items.map((inv) => (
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
                    <TableCell>
                      <PaymentStateBadge state={inv.payment_state} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Panel>
        ) : null}
      </Section>
    </>
  );
}
