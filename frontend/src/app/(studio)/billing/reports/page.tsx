"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { PhoneActions } from "@/components/shared/phone-actions";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { STATUS_LABEL } from "@/features/bookings/parts";
import { useCan } from "@/features/auth/me-context";
import { ExpenseDialog, type CrewPay } from "@/features/billing/dialogs";
import { useBillingRange, type BillingRange } from "@/features/billing/date-range";
import { displayPhone } from "@/features/clients/people";
import { useStudio, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatDate, formatPaise } from "@/lib/format";
import { fillTemplate, firstName, templateFor } from "@/lib/message-templates";
import { useRegion } from "@/lib/region";
import { cn } from "@/lib/utils";
import { Receivables, StudioPnl, YearView } from "@/features/reports/finance-reports";
import { PlanLock } from "@/features/subscription/plan-lock";

type Report = "monthly" | "receivables" | "year" | "pnl" | "dues" | "crew" | "bookings" | "gst";
const REPORTS: { value: Report; label: string; help: string }[] = [
  {
    value: "receivables",
    label: "Who owes what",
    help: "What each booking still owes, aged by how long it has been due, and what falls due this week.",
  },
  {
    value: "year",
    label: "Year",
    help: "This year against last, month by month and by where clients came from.",
  },
  {
    value: "pnl",
    label: "Studio income and spending",
    help: "Money in, booking expenses and monthly overheads for the whole studio, month by month.",
  },
  { value: "monthly", label: "Month by month", help: "Bookings, invoiced, received and spent each month." },
  { value: "dues", label: "Money owed", help: "What each client still owes today, largest first." },
  {
    value: "crew",
    label: "Crew",
    help: "Functions each crew member worked, their fees, what you paid and what's owed.",
  },
  {
    value: "bookings",
    label: "Bookings",
    help: "Bookings and queries whose first function is in the period.",
  },
  {
    value: "gst",
    label: "GST",
    help: "One month's GST by state, B2B or B2C and rate, with input tax credit from suppliers' bills.",
  },
];

/** The last 12 months, newest first, as "2026-11". */
function recentMonths(): string[] {
  const out: string[] = [];
  const d = new Date();
  d.setDate(1);
  for (let i = 0; i < 12; i++) {
    out.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`);
    d.setMonth(d.getMonth() - 1);
  }
  return out;
}

function Gst({ month, onMonth }: { month: string; onMonth: (m: string) => void }) {
  const qc = useQueryClient();
  const q = useQuery({
    queryKey: ["reports", "gst", month],
    queryFn: () => call(api.GET("/api/v1/reports/gst", { params: { query: { month } } })),
  });
  const [auditor, setAuditor] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const email = auditor ?? q.data?.auditor_email ?? "";
  async function saveAndSend() {
    setBusy(true);
    try {
      if (email.trim() !== (q.data?.auditor_email ?? "")) {
        await call(api.PUT("/api/v1/reports/gst/auditor", { body: { auditor_email: email.trim() || null } }));
        await qc.invalidateQueries({ queryKey: ["reports", "gst"] });
      }
      await call(api.POST("/api/v1/reports/gst/send", { params: { query: { month } } }));
      toast.success(`GST summary sent to ${email.trim()}`);
    } catch (e) {
      showError(e, "Couldn't send the summary.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="flex flex-wrap items-end gap-3">
        <div className="space-y-1.5">
          <Label htmlFor="gst-month">Month</Label>
          <NativeSelect
            id="gst-month"
            className="w-44"
            value={month}
            onChange={(e) => onMonth(e.target.value)}
          >
            {recentMonths().map((m) => (
              <option key={m} value={m}>
                {monthName(m)}
              </option>
            ))}
          </NativeSelect>
        </div>
        <a
          href={`/api/v1/reports/gst.xlsx?month=${month}`}
          download
          className={buttonVariants({ variant: "outline" })}
        >
          GST to Excel
        </a>
      </div>
      {q.isPending ? <RowsSkeleton rows={4} /> : null}
      {q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : null}
      {q.data ? (
        <>
          <StatGroup>
            <Stat
              label="Output GST"
              value={formatPaise(q.data.output_tax_paise)}
              hint={`${q.data.b2c_invoices} B2C, ${q.data.b2b_invoices} B2B invoices`}
            />
            <Stat
              label="Input tax credit"
              value={formatPaise(q.data.input_tax_paise)}
              hint="Suppliers with a GSTIN"
            />
            <Stat
              featured
              label="Net GST"
              value={formatPaise(q.data.net_paise)}
              hint={q.data.net_paise < 0 ? "Credit carries forward" : "Output minus input"}
            />
          </StatGroup>
          {q.data.output.length === 0 ? (
            <EmptyState tone="gold" title="No invoices this month" body="Pick another month above." />
          ) : (
            <Panel flush>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>State</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead className="text-right">Rate</TableHead>
                    <TableHead className="text-right">Taxable</TableHead>
                    <TableHead className="hidden text-right sm:table-cell">CGST</TableHead>
                    <TableHead className="hidden text-right sm:table-cell">SGST</TableHead>
                    <TableHead className="hidden text-right sm:table-cell">IGST</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {q.data.output.map((r) => (
                    <TableRow key={`${r.state_code}-${r.kind}-${r.rate}`}>
                      <TableCell className="text-ink font-medium">{r.state}</TableCell>
                      <TableCell>{r.kind}</TableCell>
                      <TableCell className="text-right tabular-nums">{r.rate}%</TableCell>
                      <TableCell className="text-right">{money(r.taxable_paise)}</TableCell>
                      <TableCell className="hidden text-right sm:table-cell">{money(r.cgst_paise)}</TableCell>
                      <TableCell className="hidden text-right sm:table-cell">{money(r.sgst_paise)}</TableCell>
                      <TableCell className="hidden text-right sm:table-cell">{money(r.igst_paise)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Panel>
          )}
          {q.data.input.length ? (
            <Panel flush>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Supplier</TableHead>
                    <TableHead className="hidden sm:table-cell">GSTIN</TableHead>
                    <TableHead className="text-right">Bills</TableHead>
                    <TableHead className="text-right">GST</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {q.data.input.map((r) => (
                    <TableRow key={r.supplier_id}>
                      <TableCell className="text-ink font-medium">{r.supplier}</TableCell>
                      <TableCell className="hidden font-mono text-xs sm:table-cell">{r.gstin}</TableCell>
                      <TableCell className="text-right tabular-nums">{r.bills}</TableCell>
                      <TableCell className="text-right">{money(r.gst_paise)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Panel>
          ) : null}
          <Panel className="space-y-3">
            <h3 className="text-subsection text-ink font-semibold">Send to your auditor</h3>
            <p className="text-ink-soft text-sm">
              Emails this month&apos;s summary. You also get a reminder on the 5th of every month.
            </p>
            <div className="flex flex-wrap items-end gap-2">
              <div className="min-w-64 flex-1 space-y-1.5">
                <Label htmlFor="gst-auditor">Auditor&apos;s email</Label>
                <Input
                  id="gst-auditor"
                  type="email"
                  value={email}
                  onChange={(e) => setAuditor(e.target.value)}
                />
              </div>
              <Button type="button" variant="outline" disabled={busy || !email.trim()} onClick={saveAndSend}>
                {busy ? "Sending…" : "Email the summary"}
              </Button>
            </div>
          </Panel>
        </>
      ) : null}
    </>
  );
}

const money = (paise: number) => <span className="tabular-nums">{formatPaise(paise)}</span>;
const monthName = (key: string) =>
  new Date(`${key}-01T00:00:00`).toLocaleDateString("en-IN", { month: "short", year: "numeric" });

function useReport<T>(name: Report, range: BillingRange, enabled: boolean, fetcher: () => Promise<T>) {
  return useQuery({ queryKey: ["reports", name, range.start, range.end], queryFn: fetcher, enabled });
}

function Monthly({ range }: { range: BillingRange }) {
  const q = useReport("monthly", range, true, () =>
    call(api.GET("/api/v1/reports/monthly", { params: { query: { start: range.start, end: range.end } } })),
  );
  if (q.isPending) return <RowsSkeleton rows={4} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const rows = q.data.rows;
  const sum = (k: keyof S["MonthRow"]) => rows.reduce((t, r) => t + (r[k] as number), 0);
  if (rows.length === 0)
    return <EmptyState tone="gold" title="Nothing in this period" body="Pick another period above." />;
  return (
    <>
      <StatGroup>
        <Stat
          label="Bookings"
          value={String(sum("bookings"))}
          hint={formatPaise(sum("booked_paise")) + " booked"}
        />
        <Stat label="Received" value={formatPaise(sum("received_paise"))} tone="success" />
        <Stat label="Spent" value={formatPaise(sum("expenses_paise"))} />
        <Stat featured label="Net" value={formatPaise(sum("net_paise"))} hint="Received minus spent" />
      </StatGroup>
      <Panel flush>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Month</TableHead>
              <TableHead className="text-right">Bookings</TableHead>
              <TableHead className="hidden text-right md:table-cell">Booked value</TableHead>
              <TableHead className="hidden text-right sm:table-cell">Invoiced</TableHead>
              <TableHead className="text-right">Received</TableHead>
              <TableHead className="hidden text-right sm:table-cell">Spent</TableHead>
              <TableHead className="text-right">Net</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((r) => (
              <TableRow key={r.month}>
                <TableCell className="text-ink font-medium">{monthName(r.month)}</TableCell>
                <TableCell className="text-right tabular-nums">{r.bookings}</TableCell>
                <TableCell className="hidden text-right md:table-cell">{money(r.booked_paise)}</TableCell>
                <TableCell className="hidden text-right sm:table-cell">{money(r.invoiced_paise)}</TableCell>
                <TableCell className="text-right">{money(r.received_paise)}</TableCell>
                <TableCell className="hidden text-right sm:table-cell">{money(r.expenses_paise)}</TableCell>
                <TableCell className={cn("text-right font-medium", r.net_paise < 0 && "text-danger")}>
                  {money(r.net_paise)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Panel>
    </>
  );
}

function Dues({ range }: { range: BillingRange }) {
  const studio = useStudio().data;
  const reminder = templateFor(studio?.message_templates, "payment_reminder");
  const q = useReport("dues", range, true, () => call(api.GET("/api/v1/reports/dues", {})));
  if (q.isPending) return <RowsSkeleton rows={4} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  if (q.data.rows.length === 0)
    return (
      <EmptyState
        tone="gold"
        title="Nobody owes you anything"
        body="Every booked booking and invoice is paid."
      />
    );
  return (
    <>
      <StatGroup>
        <Stat
          featured
          label="Owed to you"
          value={formatPaise(q.data.total_paise)}
          hint="As of today, all clients"
        />
        <Stat label="Clients" value={String(q.data.rows.length)} />
      </StatGroup>
      <Panel flush>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Client</TableHead>
              <TableHead className="hidden md:table-cell">Mobile</TableHead>
              <TableHead className="hidden text-right sm:table-cell">Charged</TableHead>
              <TableHead className="hidden text-right sm:table-cell">Received</TableHead>
              <TableHead className="text-right">Balance</TableHead>
              <TableHead className="hidden lg:table-cell">Last payment</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {q.data.rows.map((r) => (
              <TableRow key={r.client_id}>
                <TableCell className="text-ink font-medium">
                  <Link href={`/clients/${r.client_id}`} className="hover:underline">
                    {r.client_name}
                  </Link>
                </TableCell>
                <TableCell className="hidden md:table-cell">
                  {r.phone ? (
                    <PhoneActions
                      phone={r.phone}
                      display={displayPhone(r.phone)}
                      name={r.client_name}
                      message={fillTemplate(reminder, {
                        name: firstName(r.client_name),
                        studio: studio?.name,
                        total: formatPaise(r.charged_paise),
                        received: r.received_paise > 0 ? formatPaise(r.received_paise) : null,
                        balance: formatPaise(r.balance_paise),
                      })}
                    />
                  ) : (
                    <span className="text-ink-muted">—</span>
                  )}
                </TableCell>
                <TableCell className="hidden text-right sm:table-cell">{money(r.charged_paise)}</TableCell>
                <TableCell className="hidden text-right sm:table-cell">{money(r.received_paise)}</TableCell>
                <TableCell className="text-warning text-right font-medium">
                  {money(r.balance_paise)}
                </TableCell>
                <TableCell className="text-ink-soft hidden lg:table-cell">
                  {r.last_payment_on ? formatDate(r.last_payment_on) : "No payment yet"}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Panel>
    </>
  );
}

function Crew({ range }: { range: BillingRange }) {
  const can = useCan();
  const [paying, setPaying] = useState<CrewPay | null>(null);
  const q = useReport("crew", range, true, () =>
    call(api.GET("/api/v1/reports/crew", { params: { query: { start: range.start, end: range.end } } })),
  );
  if (q.isPending) return <RowsSkeleton rows={4} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const rows = q.data.rows;
  const manage = can("billing.manage");
  if (rows.length === 0)
    return (
      <EmptyState
        tone="gold"
        title="No crew work in this period"
        body="Crew assigned to booked functions show here."
      />
    );
  const sum = (k: "earned_paise" | "paid_paise" | "owed_paise") => rows.reduce((t, r) => t + r[k], 0);
  return (
    <>
      <StatGroup>
        <Stat label="Earned" value={formatPaise(sum("earned_paise"))} hint="Their fees at each function" />
        <Stat
          label="Paid"
          value={formatPaise(sum("paid_paise"))}
          tone="success"
          hint="Crew payments under Expenses"
        />
        <Stat featured label="Still owed" value={formatPaise(sum("owed_paise"))} />
      </StatGroup>
      <Panel flush>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Crew member</TableHead>
              <TableHead className="text-right">Functions</TableHead>
              <TableHead className="hidden text-right sm:table-cell">Earned</TableHead>
              <TableHead className="hidden text-right sm:table-cell">Paid</TableHead>
              <TableHead className="text-right">Still owed</TableHead>
              {manage ? (
                <TableHead>
                  <span className="sr-only">Pay</span>
                </TableHead>
              ) : null}
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((r) => (
              <TableRow key={r.crew_member_id}>
                <TableCell>
                  <span className="text-ink font-medium">{r.name}</span>
                  <span className="text-ink-soft text-caption block">{r.role}</span>
                </TableCell>
                <TableCell className="text-right tabular-nums">{r.functions}</TableCell>
                <TableCell className="hidden text-right sm:table-cell">{money(r.earned_paise)}</TableCell>
                <TableCell className="hidden text-right sm:table-cell">{money(r.paid_paise)}</TableCell>
                <TableCell className={cn("text-right font-medium", r.owed_paise > 0 && "text-warning")}>
                  {money(r.owed_paise)}
                </TableCell>
                {manage ? (
                  <TableCell className="pr-5 text-right">
                    <Button
                      size="sm"
                      variant="outline"
                      aria-label={`Pay ${r.name}`}
                      onClick={() => setPaying({ crewMemberId: r.crew_member_id, amountPaise: r.owed_paise })}
                    >
                      Pay
                    </Button>
                  </TableCell>
                ) : null}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Panel>
      <ExpenseDialog
        open={paying !== null}
        onOpenChange={(open) => !open && setPaying(null)}
        crewPay={paying ?? undefined}
      />
    </>
  );
}

function Bookings({ range }: { range: BillingRange }) {
  const q = useReport("bookings", range, true, () =>
    call(api.GET("/api/v1/reports/bookings", { params: { query: { start: range.start, end: range.end } } })),
  );
  if (q.isPending) return <RowsSkeleton rows={4} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const rows = q.data.rows;
  if (rows.length === 0)
    return <EmptyState tone="gold" title="No bookings in this period" body="Pick another period above." />;
  const booked = rows.filter((r) => r.status === "confirmed" || r.status === "completed");
  const sum = (k: "total_paise" | "received_paise" | "balance_paise") => booked.reduce((t, r) => t + r[k], 0);
  return (
    <>
      <StatGroup>
        <Stat
          label="Booked"
          value={String(booked.length)}
          hint={`${rows.length - booked.length} other (queries, cancelled)`}
        />
        <Stat label="Booked value" value={formatPaise(sum("total_paise"))} />
        <Stat label="Received" value={formatPaise(sum("received_paise"))} tone="success" />
        <Stat featured label="Balance" value={formatPaise(sum("balance_paise"))} />
      </StatGroup>
      <Panel flush>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Booking</TableHead>
              <TableHead className="hidden md:table-cell">First date</TableHead>
              <TableHead className="hidden sm:table-cell">Stage</TableHead>
              <TableHead className="hidden text-right lg:table-cell">Total</TableHead>
              <TableHead className="hidden text-right lg:table-cell">Received</TableHead>
              <TableHead className="text-right">Balance</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((r) => (
              <TableRow key={r.order_id}>
                <TableCell>
                  <Link href={`/bookings/${r.order_id}`} className="text-ink font-medium hover:underline">
                    {r.title}
                  </Link>
                  <span className="text-ink-soft text-caption block">{r.client_name}</span>
                </TableCell>
                <TableCell className="hidden tabular-nums md:table-cell">
                  {r.first_date ? formatDate(r.first_date) : "To be decided"}
                </TableCell>
                <TableCell className="hidden sm:table-cell">
                  {STATUS_LABEL[r.status as S["OrderStatus"]] ?? r.status}
                </TableCell>
                <TableCell className="hidden text-right lg:table-cell">{money(r.total_paise)}</TableCell>
                <TableCell className="hidden text-right lg:table-cell">{money(r.received_paise)}</TableCell>
                <TableCell className={cn("text-right font-medium", r.balance_paise > 0 && "text-warning")}>
                  {money(r.balance_paise)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Panel>
    </>
  );
}

function ReportsBody() {
  const range = useBillingRange();
  const params = useSearchParams();
  const { gst } = useRegion();
  const [report, setReport] = useState<Report>(() => {
    const tab = params.get("tab");
    if (tab === "gst") return gst ? "gst" : "monthly";
    return REPORTS.some((r) => r.value === tab) ? (tab as Report) : "monthly";
  });
  const [month, setMonth] = useState(() => params.get("month") ?? recentMonths()[1] ?? "");
  const [year, setYear] = useState<number | null>(null);
  const shown = REPORTS.filter((r) => r.value !== "gst" || gst);
  const info = REPORTS.find((r) => r.value === report)!;
  return (
    <section aria-labelledby="reports-title" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="reports-title" className="text-ink text-section font-semibold">
            Reports
          </h2>
          <p className="text-ink-soft text-sm">
            {info.help}
            {report === "dues" || report === "receivables"
              ? " The period above doesn't apply: it's as of today."
              : ""}
            {report === "year" ? " The period above doesn't apply." : ""}
          </p>
        </div>
        {report === "gst" || report === "year" ? null : (
          <a
            href={`/api/v1/reports/${report}.xlsx?start=${range.start}&end=${range.end}`}
            download
            className={buttonVariants({ variant: "outline" })}
          >
            Export to Excel
          </a>
        )}
      </div>
      <Tabs value={report} onValueChange={(v) => setReport(v as Report)}>
        <TabsList aria-label="Which report">
          {shown.map((r) => (
            <TabsTrigger key={r.value} value={r.value}>
              {r.label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      {report === "monthly" ? <Monthly range={range} /> : null}
      {report === "receivables" ? <Receivables /> : null}
      {report === "year" ? <YearView year={year} onYear={setYear} /> : null}
      {report === "pnl" ? <StudioPnl range={range} /> : null}
      {report === "dues" ? <Dues range={range} /> : null}
      {report === "crew" ? <Crew range={range} /> : null}
      {report === "bookings" ? <Bookings range={range} /> : null}
      {report === "gst" ? (
        <PlanLock
          feature="finance_reports"
          description="Upgrade to see your GST report, send the CA export and issue credit notes."
        >
          <Gst month={month} onMonth={setMonth} />
        </PlanLock>
      ) : null}
    </section>
  );
}

export default function ReportsPage() {
  return (
    <Suspense>
      <ReportsBody />
    </Suspense>
  );
}
