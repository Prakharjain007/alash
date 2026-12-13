"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useCan } from "@/features/auth/me-context";
import { DeliverableDialog, STATUSES, StatusBadge, type Deliverable } from "@/features/bookings/deliverables";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";

/** Every booking's deliverables: late first, grouped by where they stand. */
export default function DeliverablesPage() {
  const can = useCan();
  const full = can("bookings.read_all") && can("bookings.write");
  const qc = useQueryClient();
  const [view, setView] = useState<"open" | "mine" | "all">("open");
  const q = useQuery({
    queryKey: ["deliverables", view],
    queryFn: () =>
      call(
        api.GET("/api/v1/deliverables", {
          params: { query: { mine: view === "mine", include_delivered: view === "all" } },
        }),
      ),
  });
  const [editing, setEditing] = useState<Deliverable | null>(null);
  const rows = q.data ?? [];
  const late = rows.filter((d) => d.late);

  return (
    <PageContainer>
      <PageHeader
        title="Deliverables"
        description="Albums, films, teasers and prints across every booking: who's on each and what's late."
      />
      <Tabs value={view} onValueChange={(v) => setView(v as typeof view)}>
        <TabsList aria-label="Which deliverables">
          <TabsTrigger value="open">Open</TabsTrigger>
          <TabsTrigger value="mine">Mine</TabsTrigger>
          <TabsTrigger value="all">All, with delivered</TabsTrigger>
        </TabsList>
      </Tabs>
      {q.isPending ? <RowsSkeleton rows={5} /> : null}
      {q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : null}
      {q.data && rows.length === 0 ? (
        <EmptyState
          tone="peacock"
          title="Nothing to deliver"
          body="Add deliverables on a booking's Delivery tab, or from its quotation."
        />
      ) : null}
      {late.length ? (
        <p role="status" className="text-danger text-sm font-medium">
          {late.length} late
        </p>
      ) : null}
      {STATUSES.filter((s) => view === "all" || s.value !== "delivered").map((s) => {
        const items = rows.filter((d) => d.status === s.value);
        if (!items.length) return null;
        return (
          <Panel key={s.value} flush>
            <h2 className="text-subsection text-ink border-line border-b px-5 py-3 font-semibold">
              {s.label} <span className="text-ink-muted font-normal tabular-nums">{items.length}</span>
            </h2>
            <ul className="divide-line divide-y">
              {items.map((d) => (
                <li key={d.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-3">
                  <div className="min-w-0">
                    <button
                      type="button"
                      className="text-ink text-left text-sm font-medium hover:underline"
                      onClick={() => setEditing(d)}
                    >
                      {d.name}
                    </button>
                    <p className="text-ink-muted text-caption">
                      <Link href={`/bookings/${d.order_id}?tab=delivery`} className="hover:underline">
                        {d.order_number} {d.order_title}
                      </Link>
                      {d.assignee_name ? ` · ${d.assignee_name}` : " · nobody yet"}
                      {d.due_on ? ` · due ${formatDate(d.due_on)}` : ""}
                    </p>
                  </div>
                  <StatusBadge d={d} />
                </li>
              ))}
            </ul>
          </Panel>
        );
      })}
      {editing ? (
        <DeliverableDialog
          d={editing}
          orderId={editing.order_id}
          full={full}
          onClose={() => setEditing(null)}
          onSaved={() => void qc.invalidateQueries({ queryKey: ["deliverables"] })}
        />
      ) : null}
    </PageContainer>
  );
}
