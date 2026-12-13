"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Mail, MapPin, Pencil, Phone, Tag } from "lucide-react";
import Link from "next/link";
import { use, useState, type ReactNode } from "react";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { ClientStatusBadge, LostAction } from "@/features/clients/client-status";
import { PhoneActions } from "@/components/shared/phone-actions";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan } from "@/features/auth/me-context";
import { useLedger } from "@/features/billing/api";
import { BillingGate } from "@/features/billing/billing-gate";
import { PaymentDialog } from "@/features/billing/dialogs";
import { ClientBookings } from "@/features/clients/client-bookings";
import { ClientDialog } from "@/features/clients/client-dialog";
import { displayPhone } from "@/features/clients/people";
import { TaskList } from "@/features/crm/tasks";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate, formatDisplayName, formatPaise } from "@/lib/format";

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
        <h2 id={id} className="text-ink text-section font-bold">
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
            <Stat
              label="Charged"
              value={formatPaise(ledger.data.invoiced_paise + ledger.data.agreed_paise)}
              hint={
                ledger.data.agreed_paise
                  ? `${formatPaise(ledger.data.agreed_paise)} agreed on bookings, not invoiced yet`
                  : "Issued invoices"
              }
            />
            <Stat label="Received" value={formatPaise(ledger.data.received_paise)} tone="success" />
            {ledger.data.balance_paise < 0 ? (
              <Stat
                label="In credit"
                value={formatPaise(-ledger.data.balance_paise)}
                tone="success"
                hint="Paid ahead of what's charged so far"
              />
            ) : (
              <Stat
                label="Balance due"
                value={formatPaise(ledger.data.balance_paise)}
                tone={ledger.data.balance_paise > 0 ? "warning" : "default"}
              />
            )}
          </StatGroup>
          {ledger.data.entries.length === 0 ? (
            <EmptyState
              tone="info"
              title="No charges or payments yet"
              body="Booked bookings, invoices and payments for this client appear here with a running balance."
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
                        ) : e.kind === "booking" ? (
                          <Link href={`/bookings/${e.document_id}?tab=money`} className="hover:underline">
                            {e.reference}
                            <span className="text-ink-muted text-caption block">{e.description}</span>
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
                        {e.balance_paise < 0
                          ? `${formatPaise(-e.balance_paise)} in credit`
                          : formatPaise(e.balance_paise)}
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
  if (client.isPending) return <RowsSkeleton rows={5} />;
  if (client.isError) return <ErrorState error={client.error} onRetry={() => client.refetch()} />;
  const c = client.data;
  return (
    <PageContainer width="detail">
      <PageHeader
        back={{ href: "/clients", label: "Clients" }}
        assistant={{ area: "client", record: { kind: "client", id } }}
        title={formatDisplayName(c.full_name)}
        description={
          <span className="flex flex-wrap items-center gap-2">
            <ClientStatusBadge client={c} />
            {c.status === "lost" && c.lost_reason ? (
              <span className="text-ink-soft text-sm">{c.lost_reason}</span>
            ) : null}
          </span>
        }
        actions={
          can("clients.write") ? (
            <>
              <LostAction client={c} />
              <Button variant="outline" onClick={() => setEditing(true)}>
                <Pencil aria-hidden />
                Edit client
              </Button>
            </>
          ) : null
        }
      />

      {c.phone || c.email || c.city || c.company || c.source ? (
        <ClientSection id="c-details" title="Contact details">
          <Panel>
            <dl className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {c.phone ? (
                <div className="min-w-0">
                  <dt className="text-burgundy flex items-center gap-2 text-sm font-semibold">
                    <Phone className="size-4" aria-hidden /> Mobile
                  </dt>
                  <dd className="mt-1 text-sm font-medium">
                    <PhoneActions
                      phone={c.phone}
                      display={displayPhone(c.phone)}
                      name={c.full_name}
                      className="[&_a]:size-11"
                    />
                  </dd>
                </div>
              ) : null}
              {c.email ? (
                <div className="min-w-0">
                  <dt className="text-burgundy flex items-center gap-2 text-sm font-semibold">
                    <Mail className="size-4" aria-hidden /> Email
                  </dt>
                  <dd className="mt-1 text-sm wrap-anywhere">
                    <a href={`mailto:${c.email}`} className="font-medium underline underline-offset-4">
                      {c.email}
                    </a>
                  </dd>
                </div>
              ) : null}
              {[
                { label: "City", value: c.city, icon: MapPin },
                { label: "Company", value: c.company, icon: Building2 },
                { label: "Source", value: c.source, icon: Tag },
              ].map(({ label, value, icon: Icon }) =>
                value ? (
                  <div key={label} className="min-w-0">
                    <dt className="text-burgundy flex items-center gap-2 text-sm font-semibold">
                      <Icon className="size-4" aria-hidden /> {label}
                    </dt>
                    <dd className="mt-1 text-sm font-medium wrap-anywhere">{value}</dd>
                  </div>
                ) : null,
              )}
            </dl>
          </Panel>
        </ClientSection>
      ) : null}

      {(c.contacts ?? []).length > 0 ? (
        <ClientSection id="c-contacts" title="Family contacts">
          <Panel flush>
            <ul className="divide-line divide-y">
              {(c.contacts ?? []).map((p, i) => (
                <li
                  key={`${p.name}-${i}`}
                  className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 text-sm"
                >
                  <span>
                    <span className="text-ink font-medium">{p.name}</span>
                    {p.relation ? <span className="text-ink-soft"> · {p.relation}</span> : null}
                  </span>
                  {p.phone ? (
                    <PhoneActions phone={p.phone} display={displayPhone(p.phone)} name={p.name} />
                  ) : (
                    <span className="text-ink-muted">No mobile</span>
                  )}
                </li>
              ))}
            </ul>
          </Panel>
        </ClientSection>
      ) : null}

      <ClientSection
        id="c-notes"
        title="Notes"
        actions={
          can("clients.write") ? (
            <Button variant="outline" size="sm" onClick={() => setEditing(true)}>
              {c.notes ? "Edit notes" : "Add notes"}
            </Button>
          ) : null
        }
      >
        <Panel>
          {c.notes ? (
            <p className="text-ink max-w-prose text-sm whitespace-pre-line">{c.notes}</p>
          ) : (
            <p className="text-ink-muted text-sm">
              Nothing yet. Keep what the family likes, who decides, and anything to remember.
            </p>
          )}
        </Panel>
      </ClientSection>

      <ClientSection id="c-bookings" title="Bookings">
        <ClientBookings clientId={id} phone={c.phone} />
      </ClientSection>

      <section aria-labelledby="c-tasks" className="space-y-4">
        <h2 id="c-tasks" className="text-ink text-section font-bold">
          Tasks and reminders
        </h2>
        <TaskList filter={{ client_id: id, include_done: true }} clientId={id} compact />
      </section>

      {can("finance.read") ? (
        <BillingGate
          inline
          locked={
            <p className="text-ink-soft text-sm">
              Unlock billing under Bookings above to see this client&apos;s account book.
            </p>
          }
        >
          <div className="space-y-8">
            <AccountBook clientId={id} />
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
