"use client";

import {
  AlertTriangle,
  Banknote,
  CircleCheck,
  History,
  Hourglass,
  IndianRupee,
  ListOrdered,
  ReceiptText,
  Undo2,
} from "lucide-react";
import Link from "next/link";
import { use, useState } from "react";
import { toast } from "sonner";

import { PageContainer, PageHeader, Panel, Section } from "@/components/layout/page";
import { RowActions } from "@/components/shared/row-actions";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan } from "@/features/auth/me-context";
import {
  METHOD_LABELS,
  useInvoice,
  useLinkPayment,
  usePayments,
  useRefreshBilling,
  useRevisions,
} from "@/features/billing/api";
import { LockBillingButton } from "@/features/billing/billing-gate";
import { CreditNoteDialog, CreditNotesTable, useCreditNotes } from "@/features/billing/credit-notes";
import { PaymentDialog } from "@/features/billing/dialogs";
import { PaymentStateBadge, TABLE_FIGURE } from "@/features/billing/parts";
import { ShareButton } from "@/features/billing/share-button";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatDate, formatPaise } from "@/lib/format";
import { useRegion } from "@/lib/region";
import { cn } from "@/lib/utils";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

export default function InvoicePage({ params }: { params: Promise<{ id: string }> }) {
  const { gst } = useRegion();
  const { id } = use(params);
  const can = useCan();
  const invoice = useInvoice(id);
  const payments = usePayments({ invoice_id: id });
  const revisions = useRevisions(id);
  const refresh = useRefreshBilling();
  const [paying, setPaying] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [crediting, setCrediting] = useState(false);
  const creditNotes = useCreditNotes(id);

  if (invoice.isPending)
    return (
      <PageContainer width="detail">
        <RowsSkeleton rows={6} />
      </PageContainer>
    );
  if (invoice.isError)
    return (
      <PageContainer width="detail">
        <ErrorState error={invoice.error} onRetry={() => invoice.refetch()} />
      </PageContainer>
    );
  const inv = invoice.data;
  const manage = can("billing.manage") && inv.status === "issued";
  const due = inv.total_paise - inv.credited_paise - inv.paid_paise;
  // Once credited, the invoice is fixed: further changes are more credit notes.
  const credited = inv.credited_paise > 0;
  const moreActions = [
    ...(inv.total_paise > inv.credited_paise
      ? [{ label: "Issue credit note", onSelect: () => setCrediting(true) }]
      : []),
    ...(credited
      ? []
      : [{ label: "Cancel invoice", destructive: true, onSelect: () => setCancelling(true) }]),
  ];

  async function cancel() {
    try {
      await call(
        api.POST("/api/v1/billing/invoices/{invoice_id}/cancel", { params: { path: { invoice_id: id } } }),
      );
      refresh();
      toast.success(`Invoice ${inv.number} cancelled`);
    } catch (e) {
      showError(e, "Couldn't cancel the invoice.");
    }
  }

  /** Opens WhatsApp with a polite reminder: the balance, the invoice link and (India) the UPI ID. */
  async function remind() {
    // Open the tab now, while the click still counts, so pop-up blockers allow it.
    const tab = window.open("", "_blank");
    if (tab) tab.opener = null; // the WhatsApp page can't reach back into the app
    try {
      const r = await call(
        api.POST("/api/v1/billing/invoices/{invoice_id}/reminder", { params: { path: { invoice_id: id } } }),
      );
      if (tab) tab.location.href = r.whatsapp_url;
      else window.location.href = r.whatsapp_url;
    } catch (e) {
      tab?.close();
      showError(e, "Couldn't prepare the reminder.");
    }
  }

  return (
    <PageContainer width="detail">
      <PageHeader
        back={{ href: "/billing/invoices", label: "Invoices" }}
        assistant={{ area: "invoice", record: { kind: "invoice", id } }}
        title={inv.number}
        meta={
          <>
            <PaymentStateBadge state={inv.payment_state} />
            <span>{inv.client_name}</span>
            <span>{formatDate(inv.issue_date)}</span>
            {inv.version > 1 ? <span>Version {inv.version}</span> : null}
            {inv.auto_managed && inv.status === "issued" ? (
              <Badge variant="neutral">Made automatically</Badge>
            ) : null}
          </>
        }
        actions={
          <>
            <LockBillingButton />
            <a href={`/api/v1/billing/invoices/${id}/pdf`} className={buttonVariants({ variant: "outline" })}>
              Download PDF
            </a>
            {can("billing.manage") ? (
              <ShareButton type="invoice" id={id} title={`Invoice ${inv.number}`} />
            ) : null}
            {manage ? (
              <>
                {credited ? null : (
                  <Link
                    href={`/billing/invoices/${id}/edit`}
                    className={buttonVariants({ variant: "outline" })}
                  >
                    Revise
                  </Link>
                )}
                {due > 0 ? (
                  <Button variant="outline" onClick={() => void remind()}>
                    <WhatsAppIcon data-icon="inline-start" aria-hidden />
                    Send reminder
                  </Button>
                ) : null}
                {due > 0 ? <Button onClick={() => setPaying(true)}>Record payment</Button> : null}
                {moreActions.length > 0 ? (
                  <RowActions label={`More actions for invoice ${inv.number}`} actions={moreActions} />
                ) : null}
              </>
            ) : null}
          </>
        }
      />

      {inv.booking_changed ? (
        <div
          role="status"
          className="border-warning/30 bg-warning-subtle mb-6 rounded-lg border px-4 py-3 text-sm"
        >
          <p className="text-warning flex items-center gap-1.5 font-medium">
            <AlertTriangle className="size-4" aria-hidden />
            The booking total changed after this invoice was made
          </p>
          <p className="text-ink mt-1">
            This invoice was edited by hand, so it isn&apos;t updated by itself. Revise it if the client
            should be billed the new total.
          </p>
        </div>
      ) : null}

      <StatGroup>
        <Stat featured icon={IndianRupee} label="Total" value={formatPaise(inv.total_paise)} />
        {credited ? (
          <Stat icon={ReceiptText} label="Credited" value={formatPaise(inv.credited_paise)} />
        ) : null}
        <Stat icon={CircleCheck} label="Received" value={formatPaise(inv.paid_paise)} />
        <Stat
          icon={Hourglass}
          label="Balance due"
          value={formatPaise(Math.max(due, 0))}
          tone={due > 0 && inv.status === "issued" ? "warning" : "default"}
          hint={inv.due_date ? `Due ${formatDate(inv.due_date)}` : undefined}
        />
      </StatGroup>

      <Section look="band" tone="gold" icon={ListOrdered} id="inv-items" title="Items">
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Item</TableHead>
                {gst ? <TableHead>SAC</TableHead> : null}
                <TableHead className="text-right">Qty</TableHead>
                <TableHead className="text-right">Rate</TableHead>
                <TableHead className="text-right">{gst ? "GST" : "Tax %"}</TableHead>
                <TableHead className="text-right">Taxable</TableHead>
                <TableHead className="text-right">Tax</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {inv.lines.map((l) => (
                <TableRow key={l.id}>
                  <TableCell className="text-ink whitespace-normal">{l.description}</TableCell>
                  {gst ? <TableCell className="text-ink-soft">{l.sac_code ?? ""}</TableCell> : null}
                  <TableCell className={TABLE_FIGURE}>{l.quantity}</TableCell>
                  <TableCell className={TABLE_FIGURE}>{formatPaise(l.unit_price_paise)}</TableCell>
                  <TableCell className={TABLE_FIGURE}>{l.gst_rate}%</TableCell>
                  <TableCell className={TABLE_FIGURE}>{formatPaise(l.taxable_paise)}</TableCell>
                  <TableCell className={TABLE_FIGURE}>{formatPaise(l.tax_paise)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <div className="border-line flex flex-col gap-6 border-t px-5 py-4 sm:flex-row sm:justify-between">
            <dl className="space-y-1 text-sm">
              <div>
                <dt className="text-ink-soft inline">Letterhead: </dt>
                <dd className="text-ink inline">
                  {inv.business_profile.name}
                  {inv.business_profile.gstin ? `, GSTIN ${inv.business_profile.gstin}` : ""}
                </dd>
              </div>
              <div>
                <dt className="text-ink-soft inline">Booking: </dt>
                <dd className="inline">
                  {inv.order_id ? (
                    <Link href={`/bookings/${inv.order_id}`} className="text-ink hover:underline">
                      Open booking
                    </Link>
                  ) : (
                    <span className="text-ink-soft">Not linked</span>
                  )}
                </dd>
              </div>
            </dl>
            <dl className="grid w-full grid-cols-[1fr_auto] gap-x-8 gap-y-1 text-sm sm:max-w-xs">
              <dt className="text-ink-soft">Taxable value</dt>
              <dd className={TABLE_FIGURE}>{formatPaise(inv.subtotal_paise)}</dd>
              {inv.igst_paise || !gst ? (
                <>
                  <dt className="text-ink-soft">{gst ? "IGST" : "Tax"}</dt>
                  <dd className={TABLE_FIGURE}>{formatPaise(inv.igst_paise)}</dd>
                </>
              ) : (
                <>
                  <dt className="text-ink-soft">CGST</dt>
                  <dd className={TABLE_FIGURE}>{formatPaise(inv.cgst_paise)}</dd>
                  <dt className="text-ink-soft">SGST</dt>
                  <dd className={TABLE_FIGURE}>{formatPaise(inv.sgst_paise)}</dd>
                </>
              )}
              <dt className="text-ink border-line mt-1 border-t pt-2 font-semibold">Total</dt>
              <dd className={cn(TABLE_FIGURE, "text-ink border-line mt-1 border-t pt-2 font-semibold")}>
                {formatPaise(inv.total_paise)}
              </dd>
            </dl>
          </div>
        </Panel>
      </Section>

      <Section look="ruled" tone="gold" icon={Banknote} id="inv-payments" title="Payments">
        {payments.isPending ? <RowsSkeleton rows={2} /> : null}
        {payments.data?.items.length === 0 ? (
          <EmptyState
            tone="gold"
            title="No payments recorded yet"
            body="Record advances and instalments against this invoice. Each payment gets its own receipt."
          />
        ) : null}
        {payments.data && payments.data.items.length > 0 ? (
          <Panel flush>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Receipt</TableHead>
                  <TableHead>Date</TableHead>
                  <TableHead>Method</TableHead>
                  <TableHead className="text-right">Amount</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {payments.data.items.map((p) => (
                  <TableRow key={p.id} className={cn(p.voided && "text-ink-muted")}>
                    <TableCell>
                      {p.credit_note_id ? (
                        <span className="text-ink inline-flex items-center gap-1.5 font-medium">
                          <Undo2 className="text-ink-soft size-4" aria-hidden />
                          Refund
                        </span>
                      ) : (
                        <a
                          href={`/api/v1/billing/payments/${p.id}/receipt`}
                          className={cn("text-ink font-medium hover:underline", p.voided && "line-through")}
                        >
                          Receipt {p.receipt_number}
                        </a>
                      )}
                      {p.voided ? (
                        <Badge variant="neutral" className="ml-2">
                          Voided
                        </Badge>
                      ) : null}
                    </TableCell>
                    <TableCell className="text-ink-soft">{formatDate(p.paid_on)}</TableCell>
                    <TableCell className="text-ink-soft">
                      {METHOD_LABELS[p.method]}
                      {p.reference ? `, ${p.reference}` : ""}
                    </TableCell>
                    <TableCell className={cn(TABLE_FIGURE, p.voided ? "line-through" : "text-ink")}>
                      {formatPaise(p.amount_paise)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Panel>
        ) : null}
        {manage && due > 0 ? <UnlinkedPayments invoice={inv} due={due} /> : null}
      </Section>

      {creditNotes.data && creditNotes.data.length > 0 ? (
        <Section look="ruled" tone="gold" icon={ReceiptText} id="inv-credit-notes" title="Credit notes">
          <CreditNotesTable notes={creditNotes.data} />
        </Section>
      ) : null}

      {revisions.data && revisions.data.length > 0 ? (
        <Section look="ruled" tone="gold" icon={History} id="inv-history" title="Earlier versions">
          <Panel flush>
            <ul className="divide-line divide-y text-sm">
              {revisions.data.map((r) => (
                <li key={r.version} className="flex flex-wrap justify-between gap-2 px-5 py-3">
                  <span className="text-ink">
                    Version {r.version}
                    <span className="text-ink-soft">, replaced {formatDate(r.created_at)}</span>
                  </span>
                  <span className="tabular-nums">{formatPaise(r.total_paise)}</span>
                </li>
              ))}
            </ul>
          </Panel>
        </Section>
      ) : null}

      <PaymentDialog
        open={paying}
        onOpenChange={setPaying}
        context={{ invoiceId: id, suggestedPaise: Math.max(due, 0) }}
      />
      <CreditNoteDialog invoice={inv} open={crediting} onOpenChange={setCrediting} />
      <AlertDialog open={cancelling} onOpenChange={setCancelling}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Cancel invoice {inv.number}?</AlertDialogTitle>
            <AlertDialogDescription>
              The number stays used and the PDF is marked cancelled. Invoices with payments can&apos;t be
              cancelled.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep invoice</AlertDialogCancel>
            <AlertDialogAction
              className="bg-danger hover:bg-danger/90 text-white"
              onClick={() => {
                setCancelling(false);
                void cancel();
              }}
            >
              Cancel invoice
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </PageContainer>
  );
}

/**
 * Money this client has paid that isn't on any invoice yet (an advance taken at booking, say).
 * One click counts it towards this invoice.
 */
function UnlinkedPayments({ invoice, due }: { invoice: S["InvoiceOut"]; due: number }) {
  const unlinked = usePayments({ client_id: invoice.client_id, unlinked: true });
  const link = useLinkPayment();
  const fits = (unlinked.data?.items ?? []).filter(
    (p) => p.amount_paise <= due && (!p.order_id || !invoice.order_id || p.order_id === invoice.order_id),
  );
  if (fits.length === 0) return null;
  return (
    <Panel className="border-champagne/60 space-y-3">
      <div>
        <p className="text-ink text-subsection font-semibold">Received earlier, not on an invoice</p>
        <p className="text-ink-soft text-sm">
          {invoice.client_name} has paid this before. Count it towards this invoice so the balance is right.
        </p>
      </div>
      <ul className="divide-line divide-y">
        {fits.map((p) => (
          <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5">
            <span className="text-sm">
              <span className="text-ink font-medium">Receipt {p.receipt_number}</span>
              <span className="text-ink-soft">
                {" "}
                {formatDate(p.paid_on)}, {METHOD_LABELS[p.method]}
              </span>
            </span>
            <span className="flex items-center gap-3">
              <span className="text-ink text-sm font-medium tabular-nums">{formatPaise(p.amount_paise)}</span>
              <Button
                size="sm"
                variant="outline"
                state={link.status}
                disabled={link.isPending}
                onClick={() =>
                  link.mutate(
                    { paymentId: p.id, invoiceId: invoice.id },
                    {
                      onSuccess: () =>
                        toast.success(`Receipt ${p.receipt_number} now counts towards this invoice`),
                      onError: (e) =>
                        toast.error(e instanceof Error ? e.message : "Couldn't link the payment."),
                    },
                  )
                }
              >
                Count towards this invoice
              </Button>
            </span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
