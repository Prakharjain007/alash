"use client";

import Link from "next/link";
import { useState } from "react";

import { Panel } from "@/components/layout/page";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { formatDate, formatPaise } from "@/lib/format";

import { useQuotations } from "./api";
import { QuotationDialog } from "./dialogs";
import { ShareDialog } from "./share-button";

/**
 * Quotations with their version history. Each wedding has its own quotation, so they are managed on
 * the booking's Quotation tab; the billing Quotations tab and the client page show them read-only and
 * link to the booking.
 */
export function QuotationList({
  clientId,
  orderId,
  phone,
  readOnly = false,
}: {
  clientId?: string;
  orderId?: string;
  phone?: string | null;
  readOnly?: boolean;
}) {
  const can = useCan();
  const query = useQuotations({ client_id: clientId, order_id: orderId });
  const [dialog, setDialog] = useState<{ open: boolean; quotation?: S["QuotationOut"] }>({ open: false });
  const [sharing, setSharing] = useState<S["QuotationOut"] | null>(null);
  const manage = can("billing.manage") && !readOnly;
  const items = query.data ?? [];
  return (
    <div className="space-y-4">
      {manage ? (
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={() => setDialog({ open: true })}>
            Upload quotation
          </Button>
        </div>
      ) : null}
      {query.isPending ? <RowsSkeleton rows={2} /> : null}
      {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}
      {query.data?.length === 0 ? (
        <EmptyState
          title="No quotations yet"
          body={
            readOnly
              ? "Quotations are added on each booking's Quotation tab."
              : "Upload the quote PDF you designed and send it on WhatsApp. Revisions replace what the client sees; earlier versions stay here."
          }
        />
      ) : null}
      {items.length > 0 ? (
        <Panel flush>
          <ul className="divide-line divide-y">
            {items.map((q) => (
              <li key={q.id} className="space-y-2 px-5 py-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 space-y-0.5">
                    {/* Who the quotation is for leads; the quotation's own title sits under it. */}
                    {readOnly && (q.order_id || !clientId) ? (
                      <Link
                        href={
                          q.order_id ? `/bookings/${q.order_id}?tab=quotation` : `/clients/${q.client_id}`
                        }
                        className="text-ink font-display text-xl leading-6 font-semibold underline-offset-4 hover:underline"
                      >
                        {q.client_name}
                      </Link>
                    ) : (
                      <p className="text-ink font-display text-xl leading-6 font-semibold">{q.client_name}</p>
                    )}
                    <p className="text-ink-soft text-sm">
                      {q.title}, version {q.current_version}, updated {formatDate(q.updated_at)}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {q.amount_paise ? (
                      <span className="text-ink mr-2 text-sm font-medium tabular-nums">
                        {formatPaise(q.amount_paise)}
                      </span>
                    ) : null}
                    <a
                      href={q.versions[0]?.download_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className={buttonVariants({ variant: "outline", size: "sm" })}
                    >
                      Open PDF
                    </a>
                    {readOnly && q.order_id ? (
                      <Link
                        href={`/bookings/${q.order_id}?tab=quotation`}
                        className={buttonVariants({ variant: "ghost", size: "sm" })}
                      >
                        Open booking
                      </Link>
                    ) : readOnly && !clientId ? (
                      // Only on Billing → Quotations; on the client's own page this would link to itself.
                      <Link
                        href={`/clients/${q.client_id}`}
                        className={buttonVariants({ variant: "ghost", size: "sm" })}
                      >
                        Open client
                      </Link>
                    ) : null}
                    {manage ? (
                      <>
                        <Button size="sm" onClick={() => setSharing(q)}>
                          Send on WhatsApp
                        </Button>
                        <Link
                          href={`/billing/invoices/new?client=${q.client_id}${q.order_id ? `&order=${q.order_id}` : ""}&quotation=${q.id}`}
                          className={buttonVariants({ variant: "outline", size: "sm" })}
                        >
                          Create invoice
                        </Link>
                        <RowActions
                          label={`Actions for ${q.title}`}
                          actions={[
                            {
                              label: "Upload revision",
                              onSelect: () => setDialog({ open: true, quotation: q }),
                            },
                          ]}
                        />
                      </>
                    ) : null}
                  </div>
                </div>
                {q.versions.length > 1 ? (
                  <details className="text-sm">
                    <summary className="text-ink-soft hover:text-ink w-fit cursor-pointer">
                      Earlier versions
                    </summary>
                    <ul className="mt-1 space-y-1 pl-4">
                      {q.versions.slice(1).map((v) => (
                        <li key={v.version}>
                          <a
                            href={v.download_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="hover:underline"
                          >
                            Version {v.version}, {formatDate(v.created_at)}
                          </a>
                          {v.note ? <span className="text-ink-soft">: {v.note}</span> : null}
                        </li>
                      ))}
                    </ul>
                  </details>
                ) : null}
                {q.invoice_ids.length > 0 ? (
                  <p className="text-ink-soft text-sm">
                    Invoiced:{" "}
                    {q.invoice_ids.map((id, i) => (
                      <Link key={id} href={`/billing/invoices/${id}`} className="text-ink hover:underline">
                        {i > 0 ? ", " : ""}open invoice
                      </Link>
                    ))}
                  </p>
                ) : null}
              </li>
            ))}
          </ul>
        </Panel>
      ) : null}
      <QuotationDialog
        open={dialog.open}
        quotation={dialog.quotation}
        clientId={clientId}
        orderId={orderId}
        onOpenChange={(open) => setDialog((s) => ({ ...s, open }))}
      />
      {sharing ? (
        <ShareDialog
          type="quotation"
          id={sharing.id}
          title={sharing.title}
          phone={phone}
          open
          onOpenChange={(o) => !o && setSharing(null)}
        />
      ) : null}
    </div>
  );
}
