"use client";

import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { FileDrop } from "@/components/shared/file-drop";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import {
  QUOTE_FILE_ACCEPT,
  quoteFileError,
  uploadQuotationFile,
  useLockStatus,
  useQuotations,
  useRefreshBilling,
} from "@/features/billing/api";
import { UnlockForm } from "@/features/billing/billing-gate";
import { QuotationList } from "@/features/billing/quotation-list";
import { quoteStatus } from "@/features/billing/quote-status";
import { StatusBadge } from "@/features/bookings/parts";
import { useBookings, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatPaise } from "@/lib/format";

function when(b: S["OrderSummary"]): string {
  if (!b.first_date) return "No date yet";
  if (!b.last_date || b.last_date === b.first_date) return formatDate(b.first_date);
  return `${formatDate(b.first_date)} to ${formatDate(b.last_date)}`;
}

function QuoteDrop({ booking, clientId }: { booking: S["OrderSummary"]; clientId: string }) {
  const refresh = useRefreshBilling();
  const [busy, setBusy] = useState(false);
  return (
    <FileDrop
      accept={QUOTE_FILE_ACCEPT}
      label="Drop a quotation file"
      hint="Adds it as the next version"
      busy={busy}
      className="py-3"
      onFile={async (file) => {
        const bad = quoteFileError(file);
        if (bad) return void toast.error(bad);
        setBusy(true);
        try {
          const key = await uploadQuotationFile(file);
          const q = await call(
            api.POST("/api/v1/billing/quotations", {
              body: {
                client_id: clientId,
                order_id: booking.id,
                title: `Quotation for ${booking.title}`,
                key,
                amount_paise: booking.total_amount_paise || null,
                note: file.name.slice(0, 300),
              },
            }),
          );
          refresh();
          toast.success(`${booking.title}: quotation version ${q.current_version} added`);
        } catch (e) {
          toast.error(e instanceof ApiError ? e.message : "The upload didn't finish. Try again.");
        } finally {
          setBusy(false);
        }
      }}
    />
  );
}

/** Bookings by stage: work in hand first, closed ones folded away. */
const GROUPS: { id: string; title: string; statuses: S["OrderStatus"][]; collapsed?: boolean }[] = [
  { id: "booked", title: "Booked", statuses: ["confirmed"] },
  { id: "queries", title: "Queries", statuses: ["quoted"] },
  { id: "completed", title: "Completed", statuses: ["completed"] },
  { id: "closed", title: "Cancelled or declined", statuses: ["cancelled", "declined"], collapsed: true },
];

/**
 * The client's bookings, grouped by stage, each with its stage and, for people who see money, its quotation:
 * where it stands, a link to open it, and a drop zone for a new version.
 */
export function ClientBookings({ clientId, phone }: { clientId: string; phone: string | null }) {
  const can = useCan();
  const money = can("finance.read");
  const lock = useLockStatus(money);
  const unlocked = Boolean(lock.data && (!lock.data.passcode_set || lock.data.unlocked_until));
  const bookings = useBookings({ q: "", offset: 0, client_id: clientId });
  const quotes = useQuotations({ client_id: clientId }, money && unlocked);
  const byOrder = new Map((quotes.data ?? []).filter((q) => q.order_id).map((q) => [q.order_id!, q]));
  const loose = (quotes.data ?? []).filter((q) => !q.order_id);
  const [showClosed, setShowClosed] = useState(false);

  // The page's one passcode form: unlocking here also opens the account book below.
  const unlock = money && !unlocked && !lock.isPending ? <UnlockForm inline /> : null;
  if (bookings.isPending) return <RowsSkeleton rows={2} />;
  const items = bookings.data?.items ?? [];

  if (bookings.isError) return <ErrorState error={bookings.error} onRetry={() => bookings.refetch()} />;
  if (bookings.data.items.length === 0 && loose.length === 0)
    return (
      <div className="space-y-5">
        {unlock}
        <EmptyState
          tone="info"
          title="No bookings yet"
          body="Bookings you create for this client appear here."
        />
      </div>
    );

  const card = (b: (typeof items)[number]) => {
    const q = byOrder.get(b.id);
    const status = q ? quoteStatus(q) : null;
    return (
      <li key={b.id}>
        <Panel className="flex h-full flex-col gap-3">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0">
              <Link
                href={`/bookings/${b.id}`}
                className="font-display text-ink text-xl leading-6 font-semibold hover:underline"
              >
                {b.title}
              </Link>
              <p className="text-ink-soft text-sm tabular-nums">
                {when(b)}, {b.function_count} {b.function_count === 1 ? "function" : "functions"}
              </p>
            </div>
            <StatusBadge status={b.status} />
          </div>
          {money && unlocked ? (
            <div className="border-line mt-auto space-y-2 border-t pt-3">
              {q && status ? (
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="min-w-0 space-y-1">
                    <p className="text-ink text-sm font-medium">
                      Quotation, version {q.current_version}
                      {q.totals?.total_paise || q.amount_paise ? (
                        <span className="text-ink-soft font-normal tabular-nums">
                          , {formatPaise(q.totals?.total_paise ?? q.amount_paise)}
                        </span>
                      ) : null}
                    </p>
                    <p className="flex flex-wrap gap-1.5">
                      <Badge variant={status.variant}>{status.label}</Badge>
                      {q.out_of_date.length > 0 ? <Badge variant="warning">Booking changed</Badge> : null}
                    </p>
                  </div>
                  <div className="flex gap-1">
                    <a
                      href={q.versions[0]?.download_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className={buttonVariants({ variant: "ghost", size: "sm" })}
                    >
                      Open
                    </a>
                    <Link
                      href={`/bookings/${b.id}?tab=quotation`}
                      className={buttonVariants({ variant: "outline", size: "sm" })}
                    >
                      Manage
                    </Link>
                  </div>
                </div>
              ) : (
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-ink-soft text-sm">No quotation yet</p>
                  <Link
                    href={`/bookings/${b.id}?tab=quotation`}
                    className={buttonVariants({ variant: "outline", size: "sm" })}
                  >
                    Make or upload
                  </Link>
                </div>
              )}
              {can("billing.manage") ? <QuoteDrop booking={b} clientId={clientId} /> : null}
            </div>
          ) : null}
        </Panel>
      </li>
    );
  };

  return (
    <div className="space-y-5">
      {unlock}
      {GROUPS.map((grp) => {
        const list = items.filter((b) => grp.statuses.includes(b.status));
        if (list.length === 0) return null;
        const hidden = grp.collapsed && !showClosed;
        return (
          <section key={grp.id} aria-labelledby={`cb-${grp.id}`} className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 id={`cb-${grp.id}`} className="text-subsection text-ink font-semibold">
                {grp.title} <span className="text-ink-muted font-normal tabular-nums">({list.length})</span>
              </h3>
              {grp.collapsed ? (
                <Button
                  variant="ghost"
                  size="sm"
                  aria-expanded={!hidden}
                  onClick={() => setShowClosed((v) => !v)}
                >
                  {hidden ? "Show" : "Hide"}
                </Button>
              ) : null}
            </div>
            {hidden ? null : (
              <ul className="grid gap-3 md:grid-cols-2" aria-label={grp.title}>
                {list.map(card)}
              </ul>
            )}
          </section>
        );
      })}
      {money && unlocked && loose.length > 0 ? (
        <div className="space-y-2 pt-2">
          <h3 className="text-subsection font-semibold">Quotations not linked to a booking</h3>
          <QuotationList clientId={clientId} phone={phone} readOnly unlinkedOnly />
        </div>
      ) : null}
    </div>
  );
}
