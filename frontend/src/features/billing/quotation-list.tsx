"use client";

import Link from "next/link";
import { useState } from "react";

import { Panel } from "@/components/layout/page";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { formatDate, formatPaise } from "@/lib/format";

import { useQuotations } from "./api";
import { QuotationDialog } from "./dialogs";
import { quoteStatus } from "./quote-status";

/**
 * Quotations across bookings (Billing → Quotations, and a client's unlinked quotes). Each booking's
 * quotation is made, sent and revised on the booking's Quotation tab; this list links there.
 * Older quotations that aren't linked to a booking can still get a revised upload here.
 */
export function QuotationList({
  clientId,
  orderId,
  unlinkedOnly = false,
}: {
  clientId?: string;
  orderId?: string;
  phone?: string | null;
  readOnly?: boolean;
  unlinkedOnly?: boolean;
}) {
  const can = useCan();
  const query = useQuotations({ client_id: clientId, order_id: orderId });
  const [revising, setRevising] = useState<S["QuotationOut"] | null>(null);
  const items = (query.data ?? []).filter((q) => !unlinkedOnly || !q.order_id);
  return (
    <div className="space-y-4">
      {query.isPending ? <RowsSkeleton rows={2} /> : null}
      {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}
      {query.data && items.length === 0 ? (
        <EmptyState
          tone="gold"
          title="No quotations yet"
          body="Make or upload a quotation on a booking's Quotation tab. It shows up here too."
        />
      ) : null}
      {items.length > 0 ? (
        <Panel flush>
          <ul className="divide-line divide-y">
            {items.map((q) => {
              const status = quoteStatus(q);
              const total = q.totals?.total_paise ?? q.amount_paise;
              return (
                <li key={q.id} className="flex flex-wrap items-start justify-between gap-3 px-5 py-4">
                  <div className="min-w-0 space-y-1">
                    {q.order_id ? (
                      <Link
                        href={`/bookings/${q.order_id}?tab=quotation`}
                        className="text-ink font-display text-xl leading-6 font-semibold underline-offset-4 hover:underline"
                      >
                        {q.client_name}
                      </Link>
                    ) : clientId ? (
                      <p className="text-ink font-display text-xl leading-6 font-semibold">{q.client_name}</p>
                    ) : (
                      <Link
                        href={`/clients/${q.client_id}`}
                        className="text-ink font-display text-xl leading-6 font-semibold underline-offset-4 hover:underline"
                      >
                        {q.client_name}
                      </Link>
                    )}
                    <p className="text-ink-soft text-sm">
                      {q.number ? `${q.number}, ` : ""}
                      {q.title}, version {q.current_version}, updated {formatDate(q.updated_at)}
                    </p>
                    <p className="flex flex-wrap gap-1.5">
                      <Badge variant={status.variant}>{status.label}</Badge>
                      {q.out_of_date.length > 0 ? <Badge variant="warning">Booking changed</Badge> : null}
                      {q.invoice_ids.length > 0 ? <Badge variant="success">Invoiced</Badge> : null}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {total ? (
                      <span className="text-ink mr-2 text-sm font-medium tabular-nums">
                        {formatPaise(total)}
                      </span>
                    ) : null}
                    <a
                      href={q.versions[0]?.download_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className={buttonVariants({ variant: "outline", size: "sm" })}
                    >
                      Open
                    </a>
                    {q.order_id ? (
                      <Link
                        href={`/bookings/${q.order_id}?tab=quotation`}
                        className={buttonVariants({ variant: "ghost", size: "sm" })}
                      >
                        Open booking
                      </Link>
                    ) : can("billing.manage") ? (
                      <RowActions
                        label={`Actions for ${q.title}`}
                        actions={[{ label: "Upload revision", onSelect: () => setRevising(q) }]}
                      />
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ul>
        </Panel>
      ) : null}
      <QuotationDialog
        open={revising !== null}
        quotation={revising ?? undefined}
        clientId={clientId}
        onOpenChange={(open) => !open && setRevising(null)}
      />
    </div>
  );
}
