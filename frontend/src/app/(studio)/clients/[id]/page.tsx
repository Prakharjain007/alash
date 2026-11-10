"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { use, useState, type ReactNode } from "react";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan } from "@/features/auth/me-context";
import { useLedger } from "@/features/billing/api";
import { BillingGate } from "@/features/billing/billing-gate";
import { PaymentDialog } from "@/features/billing/dialogs";
import { QuotationList } from "@/features/billing/quotation-list";
import { ClientDialog } from "@/features/clients/client-dialog";
import { displayPhone } from "@/features/clients/people";
import { TaskList } from "@/features/crm/tasks";
import { useBookings, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate, formatPaise } from "@/lib/format";

const BOOKING_STATUS: Record<
  S["OrderStatus"],
  { label: string; variant: "success" | "neutral" | "danger" | "info" }
> = {
  quoted: { label: "Quotation sent", variant: "info" },
  confirmed: { label: "Confirmed", variant: "success" },
  completed: { label: "Completed", variant: "neutral" },
  cancelled: { label: "Cancelled", variant: "danger" },
};

/** A page section with an h2 whose id other code (and tests) target via aria-labelledby. */
function ClientSection({
  id,
  title,
  actions,
  children,
}: {
  id: string;
  title: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section aria-labelledby={id} className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 id={id} className="text-ink text-section font-semibold">
          {title}
        </h2>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
      {children}
    </section>
  );
}

function AccountBook({ clientId }: { clientId: string }) {
  const can = useCan();
  const ledger = useLedger(clientId);
  const [paying, setPaying] = useState(false);
  const recordButton = can("billing.manage") ? (
    <Button variant="outline" onClick={() => setPaying(true)}>
      Record payment
    </Button>
  ) : null;
  return (
    <ClientSection id="c-account" title="Account book" actions={recordButton}>
      {ledger.isPending ? <RowsSkeleton rows={3} /> : null}
      {ledger.isError ? <ErrorState error={ledger.error} onRetry={() => ledger.refetch()} /> : null}
      {ledger.data ? (
        <>
          <StatGroup>
            <Stat label="Invoiced" value={formatPaise(ledger.data.invoiced_paise)} />
            <Stat label="Received" value={formatPaise(ledger.data.received_paise)} tone="success" />
            <Stat
              label="Balance"
              value={formatPaise(ledger.data.balance_paise)}
              tone={ledger.data.balance_paise > 0 ? "warning" : "default"}
            />
          </StatGroup>
          {ledger.data.entries.length === 0 ? (
            <EmptyState
              title="No invoices or payments yet"
              body="Invoices and payments for this client's bookings appear here with a running balance."
            />
          ) : (
            <Panel flush>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead>Entry</TableHead>
                    <TableHead className="text-right">Charged</TableHead>
                    <TableHead className="text-right">Paid</TableHead>
                    <TableHead className="text-right">Balance</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {ledger.data.entries.map((e) => (
                    <TableRow key={`${e.kind}-${e.document_id}`}>
                      <TableCell className="text-ink-soft text-base tabular-nums">
                        {formatDate(e.date)}
                      </TableCell>
                      <TableCell>
                        {e.kind === "invoice" ? (
                          <Link href={`/billing/invoices/${e.document_id}`} className="hover:underline">
                            Invoice {e.reference}
                          </Link>
                        ) : (
                          <a
                            href={`/api/v1/billing/payments/${e.document_id}/receipt`}
                            className="hover:underline"
                          >
                            {e.description}, receipt {e.reference}
                          </a>
                        )}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">
                        {e.debit_paise ? formatPaise(e.debit_paise) : ""}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">
                        {e.credit_paise ? formatPaise(e.credit_paise) : ""}
                      </TableCell>
                      <TableCell className="text-ink text-right font-medium tabular-nums">
                        {formatPaise(e.balance_paise)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Panel>
          )}
        </>
      ) : null}
      <PaymentDialog open={paying} onOpenChange={setPaying} context={{ clientId }} />
    </ClientSection>
  );
}

export default function ClientPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const can = useCan();
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const client = useQuery({
    queryKey: ["client", id],
    queryFn: () => call(api.GET("/api/v1/clients/{client_id}", { params: { path: { client_id: id } } })),
  });
  const bookings = useBookings({ q: "", offset: 0, client_id: id });
  if (client.isPending) return <RowsSkeleton rows={5} />;
  if (client.isError) return <ErrorState error={client.error} onRetry={() => client.refetch()} />;
  const c = client.data;
  return (
    <PageContainer width="detail">
      <PageHeader
        back={{ href: "/clients", label: "Clients" }}
        title={c.full_name}
        meta={
          c.phone || c.email || c.city ? (
            <>
              {c.phone ? (
                <a href={`tel:${c.phone}`} className="tabular-nums hover:underline">
                  {displayPhone(c.phone)}
                </a>
              ) : null}
              {c.email ? (
                <a href={`mailto:${c.email}`} className="hover:underline">
                  {c.email}
                </a>
              ) : null}
              {c.city ? <span>{c.city}</span> : null}
            </>
          ) : undefined
        }
        actions={
          can("clients.write") ? (
            <Button variant="outline" onClick={() => setEditing(true)}>
              Edit client
            </Button>
          ) : null
        }
      />

      {c.notes ? (
        <ClientSection id="c-notes" title="Notes">
          <Panel>
            <p className="text-ink max-w-prose text-sm whitespace-pre-line">{c.notes}</p>
          </Panel>
        </ClientSection>
      ) : null}

      <ClientSection id="c-bookings" title="Bookings">
        {bookings.isPending ? <RowsSkeleton rows={2} /> : null}
        {bookings.isError ? <ErrorState error={bookings.error} onRetry={() => bookings.refetch()} /> : null}
        {bookings.data?.items.length === 0 ? (
          <EmptyState title="No bookings yet" body="Bookings you create for this client appear here." />
        ) : null}
        {bookings.data && bookings.data.items.length > 0 ? (
          <Panel flush>
            <ul className="divide-line divide-y">
              {bookings.data.items.map((b) => {
                const status = BOOKING_STATUS[b.status];
                return (
                  <li key={b.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3">
                    <span className="text-ink-soft w-24 shrink-0 text-base tabular-nums">
                      {formatDate(b.first_date)}
                    </span>
                    <Link
                      href={`/bookings/${b.id}`}
                      className="text-ink min-w-0 flex-1 font-medium hover:underline"
                    >
                      {b.title}
                    </Link>
                    {status && b.status !== "confirmed" ? (
                      <Badge variant={status.variant}>{status.label}</Badge>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          </Panel>
        ) : null}
      </ClientSection>

      <section aria-labelledby="c-tasks" className="space-y-4">
        <h2 id="c-tasks" className="text-ink text-section font-semibold">
          Tasks
        </h2>
        <TaskList filter={{ client_id: id, include_done: true }} clientId={id} compact />
      </section>

      {can("finance.read") ? (
        <BillingGate>
          <div className="space-y-8">
            <AccountBook clientId={id} />
            <ClientSection id="c-quotes" title="Quotations">
              <QuotationList clientId={id} phone={c.phone} readOnly />
            </ClientSection>
          </div>
        </BillingGate>
      ) : null}

      <ClientDialog
        open={editing}
        client={c}
        onOpenChange={setEditing}
        onSaved={(saved) => qc.setQueryData(["client", id], saved)}
      />
    </PageContainer>
  );
}
