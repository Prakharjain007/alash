"use client";

import { Image as ImageIcon } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan } from "@/features/auth/me-context";
import { METHOD_LABELS, useLinkPayment, usePayments, useRefreshBilling } from "@/features/billing/api";
import { LinkPaymentDialog } from "@/features/billing/link-payment-dialog";
import { PaymentProofDialog } from "@/features/billing/proof-dialog";
import { useBillingRange, useRangePaging } from "@/features/billing/date-range";
import { Pager, TABLE_FIGURE } from "@/features/billing/parts";
import { ShareDialog } from "@/features/billing/share-button";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatDate, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

const PAGE = 50;

type Payment = NonNullable<ReturnType<typeof usePayments>["data"]>["items"][number];

export default function PaymentsPage() {
  const can = useCan();
  const range = useBillingRange();
  const [offset, setOffset] = useRangePaging(range);
  const [sharing, setSharing] = useState<Payment | null>(null);
  const [linking, setLinking] = useState<Payment | null>(null);
  const [proving, setProving] = useState<Payment | null>(null);
  const link = useLinkPayment();
  const query = usePayments({ offset, start: range.start, end: range.end });
  const refresh = useRefreshBilling();
  const manage = can("billing.manage");

  async function voidPayment(id: string, receipt: string) {
    try {
      await call(
        api.POST("/api/v1/billing/payments/{payment_id}/void", { params: { path: { payment_id: id } } }),
      );
      refresh();
      toast.success(`Receipt ${receipt} voided`);
    } catch (e) {
      showError(e, "Couldn't void the payment.");
    }
  }

  return (
    <Section tone="gold">
      {query.isPending ? <RowsSkeleton /> : null}
      {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}
      {query.data?.items.length === 0 ? (
        <EmptyState
          tone="gold"
          title="No payments yet"
          body="Record advances and instalments as clients pay. Each one gets a receipt you can download or share."
        />
      ) : null}
      {query.data && query.data.items.length > 0 ? (
        <>
          <Panel flush>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Receipt</TableHead>
                  <TableHead>Client</TableHead>
                  <TableHead>Date</TableHead>
                  <TableHead>Method</TableHead>
                  <TableHead className="text-right">Amount</TableHead>
                  <TableHead className="w-12">
                    <span className="sr-only">Actions</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.items.map((p) => (
                  <TableRow key={p.id} className={cn(p.voided && "text-ink-muted")}>
                    <TableCell>
                      <a
                        href={`/api/v1/billing/payments/${p.id}/receipt`}
                        className={cn("text-ink font-medium hover:underline", p.voided && "line-through")}
                        aria-label={`Receipt ${p.receipt_number} PDF`}
                      >
                        {p.receipt_number}
                      </a>
                      {p.voided ? (
                        <Badge variant="neutral" className="ml-2">
                          Voided
                        </Badge>
                      ) : null}
                      {p.has_proof ? (
                        <a
                          href={`/api/v1/billing/payments/${p.id}/proof`}
                          target="_blank"
                          rel="noopener"
                          className="text-peacock text-caption ml-2 inline-flex items-center gap-1 font-medium hover:underline"
                          aria-label={`Proof of payment for receipt ${p.receipt_number}`}
                        >
                          <ImageIcon className="size-3.5" aria-hidden />
                          Proof
                        </a>
                      ) : null}
                    </TableCell>
                    <TableCell>
                      <Link href={`/clients/${p.client_id}`} className="hover:underline">
                        {p.client_name}
                      </Link>
                      {p.invoice_id && p.invoice_number ? (
                        <Link
                          href={`/billing/invoices/${p.invoice_id}`}
                          className="text-burgundy text-caption block font-medium hover:underline"
                        >
                          Invoice {p.invoice_number}
                        </Link>
                      ) : (
                        <span className="text-ink-muted text-caption block">Not against an invoice</span>
                      )}
                    </TableCell>
                    <TableCell className="text-ink-soft">{formatDate(p.paid_on)}</TableCell>
                    <TableCell className="text-ink-soft">{METHOD_LABELS[p.method]}</TableCell>
                    <TableCell className={cn(TABLE_FIGURE, p.voided ? "line-through" : "text-ink")}>
                      {formatPaise(p.amount_paise)}
                    </TableCell>
                    <TableCell className="text-right">
                      <RowActions
                        label={`Actions for receipt ${p.receipt_number}`}
                        actions={[
                          {
                            label: "Count towards an invoice",
                            onSelect: () => setLinking(p),
                            hidden: !manage || p.voided || Boolean(p.invoice_id),
                          },
                          {
                            label: "Take off the invoice",
                            onSelect: () =>
                              link.mutate(
                                { paymentId: p.id, invoiceId: null },
                                {
                                  onSuccess: () =>
                                    toast.success(`Receipt ${p.receipt_number} taken off the invoice`),
                                },
                              ),
                            hidden: !manage || p.voided || !p.invoice_id,
                          },
                          {
                            label: p.has_proof ? "Replace proof" : "Add proof",
                            onSelect: () => setProving(p),
                            hidden: !manage || p.voided,
                          },
                          { label: "Share link", onSelect: () => setSharing(p), hidden: !manage || p.voided },
                          {
                            label: "Void payment",
                            destructive: true,
                            hidden: !manage || p.voided,
                            onSelect: () => voidPayment(p.id, p.receipt_number),
                          },
                        ]}
                      />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Panel>
          <Pager offset={offset} pageSize={PAGE} total={query.data.total} onChange={setOffset} />
        </>
      ) : null}
      {sharing ? (
        <ShareDialog
          type="receipt"
          id={sharing.id}
          title={`Receipt ${sharing.receipt_number}`}
          open
          onOpenChange={(o) => !o && setSharing(null)}
        />
      ) : null}
      <LinkPaymentDialog payment={linking} onOpenChange={(o) => !o && setLinking(null)} />
      <PaymentProofDialog payment={proving} onOpenChange={(o) => !o && setProving(null)} />
    </Section>
  );
}
