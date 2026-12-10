"use client";

import { useQuery } from "@tanstack/react-query";
import { MessageCircle } from "lucide-react";
import Link from "next/link";
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";

import { Panel } from "@/components/layout/page";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton, StatsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { BillingRange } from "@/features/billing/date-range";
import { useStudio, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

import {
  AGEING_BUCKETS,
  BASIS_LABEL,
  changeText,
  overdueText,
  overdueVariant,
  receivableHref,
  reminderLink,
} from "./receivables";

const money = (paise: number) => <span className="tabular-nums">{formatPaise(paise)}</span>;
const monthName = (key: string) =>
  new Date(`${key}-01T00:00:00`).toLocaleDateString("en-GB", { month: "short", year: "numeric" });

/** Opens the studio's payment reminder in WhatsApp for one booking. */
export function RemindLink({
  owed,
  compact = false,
}: {
  owed: Parameters<typeof reminderLink>[0];
  compact?: boolean;
}) {
  const studio = useStudio().data;
  return (
    <a
      href={reminderLink(owed, studio)}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={`Remind ${owed.client_name} on WhatsApp`}
      title="Remind on WhatsApp"
      className={buttonVariants({ variant: compact ? "ghost" : "outline", size: compact ? "icon" : "sm" })}
    >
      <MessageCircle className="text-success size-4" aria-hidden />
      {compact ? null : "Remind"}
    </a>
  );
}

// --- Receivables (B9) -------------------------------------------------------------------------

export function useReceivables(enabled = true) {
  return useQuery({
    queryKey: ["reports", "receivables"],
    queryFn: () => call(api.GET("/api/v1/reports/receivables")),
    enabled,
  });
}

export function Receivables() {
  const q = useReceivables();
  if (q.isPending)
    return (
      <>
        <StatsSkeleton />
        <RowsSkeleton rows={4} />
      </>
    );
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const { rows, totals } = q.data;
  if (rows.length === 0)
    return <EmptyState title="Nothing to collect" body="Every booked booking and invoice is paid in full." />;
  const overdue = totals.total_paise - totals.not_due_paise;
  return (
    <>
      <StatGroup>
        <Stat
          featured
          label="Owed to you"
          value={formatPaise(totals.total_paise)}
          hint={rows.length === 1 ? "1 booking" : `${rows.length} bookings`}
        />
        <Stat
          label="Overdue"
          value={formatPaise(overdue)}
          tone={overdue > 0 ? "danger" : "default"}
          hint={`${formatPaise(totals.not_due_paise)} not yet due`}
        />
        <Stat
          label="Over 90 days"
          value={formatPaise(totals.d90_plus_paise)}
          tone={totals.d90_plus_paise > 0 ? "danger" : "default"}
        />
        <Stat
          label="Due this week"
          value={formatPaise(q.data.due_this_week_paise)}
          tone={q.data.due_this_week_paise > 0 ? "warning" : "default"}
          hint={
            q.data.due_this_week.length === 1
              ? "1 payment due"
              : `${q.data.due_this_week.length} payments due`
          }
        />
      </StatGroup>
      <Panel flush>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Booking</TableHead>
              {AGEING_BUCKETS.map((b) => (
                <TableHead key={b.key} className="hidden text-right lg:table-cell">
                  {b.label}
                </TableHead>
              ))}
              <TableHead className="text-right">Balance</TableHead>
              <TableHead className="w-12">
                <span className="sr-only">Remind</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((r) => (
              <TableRow key={r.order_id ?? r.invoice_id}>
                <TableCell className="min-w-0">
                  <Link href={receivableHref(r)} className="text-ink font-medium hover:underline">
                    {r.title}
                  </Link>
                  <span className="text-ink-soft text-caption block">
                    {r.client_name} · {BASIS_LABEL[r.basis]}
                  </span>
                  <Badge variant={overdueVariant(r.days_overdue)} className="mt-1.5">
                    {overdueText(r.days_overdue)}
                  </Badge>
                </TableCell>
                {AGEING_BUCKETS.map((b) => (
                  <TableCell
                    key={b.key}
                    className={cn(
                      "hidden text-right lg:table-cell",
                      r[b.key] === 0 && "text-ink-muted",
                      r[b.key] > 0 && b.key !== "not_due_paise" && "text-danger font-medium",
                    )}
                  >
                    {r[b.key] ? money(r[b.key]) : "—"}
                  </TableCell>
                ))}
                <TableCell className="text-ink text-right font-semibold">{money(r.total_paise)}</TableCell>
                <TableCell className="text-right">
                  <RemindLink
                    compact
                    owed={{
                      title: r.title,
                      client_name: r.client_name,
                      phone: r.phone,
                      charged_paise: r.charged_paise,
                      received_paise: r.received_paise,
                      balance: r.total_paise,
                    }}
                  />
                </TableCell>
              </TableRow>
            ))}
            <TableRow className="bg-surface-sunken hover:bg-surface-sunken">
              <TableCell className="text-ink font-semibold">Total</TableCell>
              {AGEING_BUCKETS.map((b) => (
                <TableCell key={b.key} className="text-ink hidden text-right font-semibold lg:table-cell">
                  {money(totals[b.key])}
                </TableCell>
              ))}
              <TableCell className="text-ink text-right font-semibold">{money(totals.total_paise)}</TableCell>
              <TableCell />
            </TableRow>
          </TableBody>
        </Table>
      </Panel>
    </>
  );
}

// --- Year view (R5) ---------------------------------------------------------------------------

const yearConfig = {
  booked_paise: { label: "This year", color: "var(--color-oxblood)" },
  last_booked_paise: { label: "Last year", color: "var(--color-champagne)" },
} satisfies ChartConfig;

const AXIS = { stroke: "var(--color-ink-muted)", fontSize: 12, tickLine: false, axisLine: false } as const;

function YearChart({
  months,
  label,
  lastLabel,
}: {
  months: S["YearMonth"][];
  label: string;
  lastLabel: string;
}) {
  const config = {
    booked_paise: { ...yearConfig.booked_paise, label },
    last_booked_paise: { ...yearConfig.last_booked_paise, label: lastLabel },
  } satisfies ChartConfig;
  return (
    <ChartContainer config={config} className="aspect-auto h-64 w-full">
      <BarChart data={months} margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke="var(--color-line)" />
        <XAxis dataKey="label" {...AXIS} tickMargin={8} />
        <YAxis hide />
        <ChartTooltip
          cursor={{ fill: "var(--color-surface-sunken)" }}
          content={
            <ChartTooltipContent
              formatter={(value, name) => (
                <div className="flex w-full justify-between gap-4">
                  <span className="text-ink-soft">{config[name as keyof typeof config]?.label}</span>
                  <span className="text-ink font-medium tabular-nums">{formatPaise(Number(value))}</span>
                </div>
              )}
            />
          }
        />
        <ChartLegend content={<ChartLegendContent />} />
        <Bar dataKey="booked_paise" fill="var(--color-booked_paise)" radius={[4, 4, 0, 0]} maxBarSize={22} />
        <Bar
          dataKey="last_booked_paise"
          fill="var(--color-last_booked_paise)"
          radius={[4, 4, 0, 0]}
          maxBarSize={22}
        />
      </BarChart>
    </ChartContainer>
  );
}

/** The starting years to offer: this one and the four before it. */
export function yearChoices(current: number): number[] {
  return [0, 1, 2, 3, 4].map((n) => current - n);
}

export function YearView({ year, onYear }: { year: number | null; onYear: (y: number) => void }) {
  const q = useQuery({
    queryKey: ["reports", "year", year],
    queryFn: () => call(api.GET("/api/v1/reports/year", { params: { query: year ? { year } : {} } })),
  });
  if (q.isPending)
    return (
      <>
        <StatsSkeleton />
        <RowsSkeleton rows={4} />
      </>
    );
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const y = q.data;
  const startYear = Number(y.start.slice(0, 4));
  const fy = y.kind === "financial";
  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-1.5">
          <Label htmlFor="year-pick">{fy ? "Financial year" : "Year"}</Label>
          <NativeSelect
            id="year-pick"
            className="w-44"
            value={String(startYear)}
            onChange={(e) => onYear(Number(e.target.value))}
          >
            {yearChoices(year ?? startYear).map((n) => (
              <option key={n} value={n}>
                {fy ? `FY ${n}-${String((n + 1) % 100).padStart(2, "0")}` : n}
              </option>
            ))}
          </NativeSelect>
        </div>
        <a
          href={`/api/v1/reports/year.xlsx?year=${startYear}`}
          download
          className={buttonVariants({ variant: "outline" })}
        >
          Year to Excel
        </a>
      </div>
      <StatGroup columns={4}>
        <Stat
          label="Bookings"
          value={String(y.this.bookings)}
          hint={changeText(y.this.bookings, y.last.bookings, y.last_label)}
        />
        <Stat
          featured
          label="Booked value"
          value={formatPaise(y.this.booked_paise)}
          hint={changeText(y.this.booked_paise, y.last.booked_paise, y.last_label)}
        />
        <Stat
          label="Received"
          value={formatPaise(y.this.received_paise)}
          tone="success"
          hint={changeText(y.this.received_paise, y.last.received_paise, y.last_label)}
        />
        <Stat
          label="Average booking"
          value={formatPaise(y.this.average_paise)}
          hint={`${formatPaise(y.last.average_paise)} in ${y.last_label}`}
        />
      </StatGroup>
      <Panel className="space-y-3">
        <h3 className="text-subsection text-ink font-semibold">Booked value by month</h3>
        <p className="text-ink-soft text-sm">
          Each booking counts in the month of its first function. The busiest months are your wedding season.
        </p>
        <YearChart months={y.months} label={y.label} lastLabel={y.last_label} />
      </Panel>
      <Panel flush>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Month</TableHead>
              <TableHead className="text-right">Bookings</TableHead>
              <TableHead className="text-right">Booked</TableHead>
              <TableHead className="hidden text-right sm:table-cell">Received</TableHead>
              <TableHead className="hidden text-right md:table-cell">Booked in {y.last_label}</TableHead>
              <TableHead className="hidden text-right lg:table-cell">Received in {y.last_label}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {y.months.map((m) => (
              <TableRow key={m.this_month}>
                <TableCell className="text-ink font-medium">{monthName(m.this_month)}</TableCell>
                <TableCell className="text-right tabular-nums">
                  {m.bookings}
                  <span className="text-ink-muted"> / {m.last_bookings}</span>
                </TableCell>
                <TableCell className="text-right">{money(m.booked_paise)}</TableCell>
                <TableCell className="hidden text-right sm:table-cell">{money(m.received_paise)}</TableCell>
                <TableCell className="text-ink-soft hidden text-right md:table-cell">
                  {money(m.last_booked_paise)}
                </TableCell>
                <TableCell className="text-ink-soft hidden text-right lg:table-cell">
                  {money(m.last_received_paise)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Panel>
      <Panel flush>
        <div className="px-5 pt-4 sm:px-6">
          <h3 className="text-subsection text-ink font-semibold">Where bookings came from</h3>
          <p className="text-ink-soft text-sm">From the source saved on each client.</p>
        </div>
        {y.sources.length === 0 ? (
          <p className="text-ink-soft px-5 py-4 text-sm sm:px-6">No bookings in either year yet.</p>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Source</TableHead>
                <TableHead className="text-right">Bookings</TableHead>
                <TableHead className="text-right">Booked</TableHead>
                <TableHead className="hidden text-right sm:table-cell">{y.last_label}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {y.sources.map((s) => (
                <TableRow key={s.source}>
                  <TableCell className="text-ink font-medium">{s.source}</TableCell>
                  <TableCell className="text-right tabular-nums">{s.bookings}</TableCell>
                  <TableCell className="text-right">{money(s.booked_paise)}</TableCell>
                  <TableCell className="text-ink-soft hidden text-right sm:table-cell">
                    {s.last_bookings} · {formatPaise(s.last_booked_paise)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </Panel>
    </>
  );
}

// --- Studio P&L (R6) --------------------------------------------------------------------------

export function StudioPnl({ range }: { range: BillingRange }) {
  const q = useQuery({
    queryKey: ["reports", "pnl", range.start, range.end],
    queryFn: () =>
      call(api.GET("/api/v1/reports/pnl", { params: { query: { start: range.start, end: range.end } } })),
  });
  if (q.isPending)
    return (
      <>
        <StatsSkeleton />
        <RowsSkeleton rows={4} />
      </>
    );
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const p = q.data;
  if (p.months.length === 0)
    return (
      <EmptyState
        title="Nothing in this period"
        body="Pick another period above, or add expenses and overheads."
      />
    );
  const most = p.categories[0]?.total_paise ?? 0;
  return (
    <>
      <StatGroup columns={4}>
        <Stat label="Received" value={formatPaise(p.received_paise)} tone="success" />
        <Stat label="Spent" value={formatPaise(p.spent_paise)} hint="Expenses and overheads" />
        <Stat
          featured
          label="Net"
          value={formatPaise(p.net_paise)}
          hint={p.net_paise < 0 ? "Spent more than received" : "Received minus spent"}
        />
        <Stat
          label="Monthly overheads"
          value={formatPaise(p.monthly_overhead_paise)}
          hint={
            <Link href="/billing/expenses#overheads" className="underline underline-offset-4">
              Change overheads
            </Link>
          }
        />
      </StatGroup>
      <Panel flush>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Month</TableHead>
              <TableHead className="text-right">Received</TableHead>
              <TableHead className="hidden text-right sm:table-cell">Expenses</TableHead>
              <TableHead className="hidden text-right sm:table-cell">Overheads</TableHead>
              <TableHead className="hidden text-right md:table-cell">Spent</TableHead>
              <TableHead className="text-right">Net</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {p.months.map((m) => (
              <TableRow key={m.month}>
                <TableCell className="text-ink font-medium">{monthName(m.month)}</TableCell>
                <TableCell className="text-right">{money(m.received_paise)}</TableCell>
                <TableCell className="hidden text-right sm:table-cell">{money(m.expenses_paise)}</TableCell>
                <TableCell className="hidden text-right sm:table-cell">{money(m.overheads_paise)}</TableCell>
                <TableCell className="hidden text-right md:table-cell">{money(m.spent_paise)}</TableCell>
                <TableCell className={cn("text-right font-medium", m.net_paise < 0 && "text-danger")}>
                  {money(m.net_paise)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Panel>
      {p.categories.length ? (
        <Panel className="space-y-3">
          <h3 className="text-subsection text-ink font-semibold">Spent by category</h3>
          <ul className="space-y-3" aria-label="Spent by category">
            {p.categories.map((c) => (
              <li key={c.key} className="space-y-1">
                <div className="flex items-baseline justify-between gap-3 text-sm">
                  <span className="text-ink">{c.label}</span>
                  <span className="text-ink font-medium tabular-nums">{formatPaise(c.total_paise)}</span>
                </div>
                <div className="bg-surface-sunken h-1.5 overflow-hidden rounded-full" aria-hidden>
                  <div
                    className="bg-champagne h-full rounded-full"
                    style={{ width: `${most ? Math.max(2, (c.total_paise / most) * 100) : 0}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        </Panel>
      ) : null}
    </>
  );
}

export { formatDate };
