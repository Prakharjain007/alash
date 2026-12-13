"use client";

import { Banknote, FileText, Wallet } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Panel, Section } from "@/components/layout/page";
import { EmptyState } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import { canRemind, RemindButton } from "@/features/bookings/detail/payment-summary";
import type { S } from "@/features/studio-data";
import { formatDate, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

import { categoryLabel, METHOD_LABELS, useExpenses, useInvoices, useLockStatus, usePayments } from "./api";
import { UnlockForm } from "./billing-gate";
import { ExpenseDialog, PaymentDialog } from "./dialogs";
import { PaymentStateBadge } from "./parts";
import { PaymentPlanSection } from "./payment-plan";
import { ShareButton } from "./share-button";

const ROW = "flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-5 py-3 text-sm sm:px-6";

/** Billing on the booking page (Money tab): payments, invoices, quotations and booking expenses. */
export function BookingMoney({ booking }: { booking: S["OrderOut"] }) {
  const can = useCan();
  const lock = useLockStatus(can("finance.read"));
  const unlocked = Boolean(lock.data && (!lock.data.passcode_set || lock.data.unlocked_until));
  const payments = usePayments({ order_id: booking.id }, unlocked);
  const invoices = useInvoices({ order_id: booking.id }, unlocked);
  const expenses = useExpenses({ order_id: booking.id }, unlocked);
  const [dialog, setDialog] = useState<"payment" | "expense" | null>(null);
  const manage = can("billing.manage");
  if (!can("finance.read")) return null;
  if (lock.isPending) return null;
  // Unlock right here: going to the Billing page and back costs the studio three taps.
  if (!unlocked) return <UnlockForm inline />;
  const spent = (expenses.data?.items ?? []).reduce((sum, e) => sum + e.amount_paise, 0);
  return (
    <div className="space-y-8">
      <Section
        look="band"
        tone="gold"
        icon={Banknote}
        id="bm-payments"
        title="Payments received"
        description="Every payment gets a receipt you can download or send."
        actions={
          <>
            <a
              href={`/api/v1/billing/orders/${booking.id}/pdf`}
              className={buttonVariants({ variant: "outline" })}
            >
              Booking PDF
            </a>
            {manage ? (
              <ShareButton type="order" id={booking.id} title={booking.title} phone={booking.client.phone} />
            ) : null}
            {canRemind(booking) ? <RemindButton booking={booking} /> : null}
            {manage ? <Button onClick={() => setDialog("payment")}>Record payment</Button> : null}
          </>
        }
      >
        {payments.data?.items.length === 0 ? (
          <EmptyState
            tone="gold"
            title="Nothing recorded yet"
            body="Record the advance and each payment as it comes in."
          />
        ) : (
          <Panel flush>
            <ul className="divide-line divide-y">
              {(payments.data?.items ?? []).map((p) => (
                <li key={p.id} className={cn(ROW, p.voided && "line-through opacity-50")}>
                  <span className="text-ink">
                    <span className="text-base tabular-nums">{formatDate(p.paid_on)}</span>
                    <span className="text-ink-soft">
                      {" "}
                      {METHOD_LABELS[p.method]}
                      {p.notes ? `, ${p.notes}` : ""}
                    </span>
                  </span>
                  <span className="flex flex-wrap items-center gap-x-4 gap-y-1">
                    <span className="text-ink text-base tabular-nums">{formatPaise(p.amount_paise)}</span>
                    {p.invoice_id && p.invoice_number ? (
                      <Link
                        href={`/billing/invoices/${p.invoice_id}`}
                        className="text-burgundy font-medium underline-offset-4 hover:underline"
                      >
                        Invoice {p.invoice_number}
                      </Link>
                    ) : null}
                    <a
                      className="text-ink-soft hover:text-ink underline-offset-4 hover:underline"
                      href={`/api/v1/billing/payments/${p.id}/receipt`}
                    >
                      Receipt {p.receipt_number}
                    </a>
                    {p.has_proof ? (
                      <a
                        className="text-peacock font-medium underline-offset-4 hover:underline"
                        href={`/api/v1/billing/payments/${p.id}/proof`}
                        target="_blank"
                        rel="noopener"
                        aria-label={`Proof of payment for receipt ${p.receipt_number}`}
                      >
                        Proof
                      </a>
                    ) : null}
                  </span>
                </li>
              ))}
            </ul>
          </Panel>
        )}
      </Section>

      <PaymentPlanSection booking={booking} manage={manage} />

      <Section
        look="ruled"
        tone="gold"
        icon={FileText}
        id="bm-invoices"
        title="Invoices"
        actions={
          manage ? (
            <Link
              href={`/billing/invoices/new?client=${booking.client.id}&order=${booking.id}`}
              className={buttonVariants({ variant: "outline" })}
            >
              Create invoice
            </Link>
          ) : null
        }
      >
        {invoices.data?.items.length === 0 ? (
          <EmptyState
            tone="gold"
            title="No invoices for this booking"
            body="Create an invoice when the client needs one."
          />
        ) : (
          <Panel flush>
            <ul className="divide-line divide-y">
              {(invoices.data?.items ?? []).map((inv) => (
                <li key={inv.id} className={ROW}>
                  <Link
                    href={`/billing/invoices/${inv.id}`}
                    className="text-ink font-medium underline-offset-4 hover:underline"
                  >
                    {inv.number}
                  </Link>
                  <span className="flex items-center gap-3">
                    <span className="text-ink text-base tabular-nums">{formatPaise(inv.total_paise)}</span>
                    <PaymentStateBadge state={inv.payment_state} />
                  </span>
                </li>
              ))}
            </ul>
          </Panel>
        )}
      </Section>

      <Section
        look="ruled"
        tone="gold"
        icon={Wallet}
        id="bm-expenses"
        title="Booking expenses"
        description={spent ? `${formatPaise(spent)} spent on this booking so far.` : undefined}
        actions={
          manage ? (
            <Button variant="outline" onClick={() => setDialog("expense")}>
              Add expense
            </Button>
          ) : null
        }
      >
        {expenses.data?.items.length === 0 ? (
          <EmptyState
            tone="gold"
            title="No expenses recorded"
            body="Add crew payments, travel and other costs for this booking."
          />
        ) : (
          <Panel flush>
            <ul className="divide-line divide-y">
              {(expenses.data?.items ?? []).map((e) => (
                <li key={e.id} className={ROW}>
                  <span className="text-ink">
                    <span className="text-base tabular-nums">{formatDate(e.spent_on)}</span>
                    <span className="text-ink-soft">
                      {" "}
                      {categoryLabel(e)}
                      {e.payee_name ? `, ${e.payee_name}` : ""}
                    </span>
                  </span>
                  <span className="text-ink text-base tabular-nums">{formatPaise(e.amount_paise)}</span>
                </li>
              ))}
            </ul>
          </Panel>
        )}
      </Section>

      <PaymentDialog
        open={dialog === "payment"}
        onOpenChange={(o) => setDialog(o ? "payment" : null)}
        context={{ orderId: booking.id, suggestedPaise: booking.balance_paise ?? undefined }}
      />
      <ExpenseDialog
        open={dialog === "expense"}
        orderId={booking.id}
        onOpenChange={(o) => setDialog(o ? "expense" : null)}
      />
    </div>
  );
}
