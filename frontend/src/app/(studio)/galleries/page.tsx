"use client";

import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan } from "@/features/auth/me-context";
import { Pager } from "@/features/billing/parts";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

type Status = S["GalleryListItem"]["status"];
const PAGE = 25;

const STATUS: Record<Status, { label: string; tone: "neutral" | "info" | "warning" | "success" | "danger" }> =
  {
    not_shared: { label: "Not shared", tone: "neutral" },
    shared: { label: "Shared", tone: "info" },
    in_selection: { label: "In selection", tone: "warning" },
    selection_done: { label: "Selection done", tone: "success" },
    expired: { label: "Expired", tone: "danger" },
  };
const TABS: (Status | null)[] = [null, "not_shared", "shared", "in_selection", "selection_done", "expired"];

/** Every booking's gallery in one list, by where it stands (Weddings, Galleries). */
export default function GalleriesPage() {
  const can = useCan();
  const [status, setStatus] = useState<Status | null>(null);
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const list = useQuery({
    queryKey: ["galleries", "list", status, q, offset],
    enabled: can("media.manage"),
    queryFn: () =>
      call(
        api.GET("/api/v1/galleries", {
          params: { query: { status: status ?? undefined, q: q || undefined, limit: PAGE, offset } },
        }),
      ),
    placeholderData: (prev) => prev,
  });

  if (!can("media.manage"))
    return (
      <PageContainer>
        <PageHeader title="Galleries" />
        <EmptyState
          tone="peacock"
          title="Not available"
          body="Ask the studio owner for access to galleries."
        />
      </PageContainer>
    );

  const counts = list.data?.counts;
  const total = counts ? Object.values(counts).reduce((a, b) => a + b, 0) : 0;

  return (
    <PageContainer>
      <PageHeader title="Galleries" description="Every wedding's gallery, by where it stands." />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="group" aria-label="Filter by status" className="flex flex-wrap gap-1.5">
          {TABS.map((t) => {
            const on = status === t;
            const n = t ? (counts?.[t] ?? 0) : total;
            return (
              <button
                key={t ?? "all"}
                type="button"
                aria-pressed={on}
                onClick={() => {
                  setStatus(t);
                  setOffset(0);
                }}
                className={cn(
                  "focus-visible:ring-burgundy rounded-full border px-3 py-1.5 text-sm outline-none focus-visible:ring-2",
                  on
                    ? "bg-oxblood border-oxblood text-paper"
                    : "border-line-strong bg-surface text-ink-soft hover:text-ink",
                )}
              >
                {t ? STATUS[t].label : "All"} <span className="tabular-nums opacity-80">{n}</span>
              </button>
            );
          })}
        </div>
        <label className="relative w-full sm:w-64">
          <span className="sr-only">Search galleries</span>
          <Search className="text-ink-muted absolute top-1/2 left-3 size-4 -translate-y-1/2" aria-hidden />
          <Input
            className="pl-9"
            placeholder="Couple or booking"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setOffset(0);
            }}
          />
        </label>
      </div>

      {list.isPending ? (
        <RowsSkeleton rows={4} />
      ) : list.isError ? (
        <ErrorState error={list.error} onRetry={() => list.refetch()} />
      ) : list.data.items.length === 0 ? (
        <EmptyState
          tone="peacock"
          title={q || status ? "No galleries match" : "No galleries yet"}
          body={
            q || status
              ? "Try another filter or search."
              : "A gallery is made when you open a booking's Album selection tab."
          }
        />
      ) : (
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="pl-5">Wedding</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="hidden text-right sm:table-cell">Photos</TableHead>
                <TableHead className="hidden text-right md:table-cell">Submitted</TableHead>
                <TableHead className="hidden md:table-cell">Shoot</TableHead>
                <TableHead className="pr-5">Links work until</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {list.data.items.map((g) => (
                <TableRow key={g.id} className="relative">
                  <TableCell className="pl-5">
                    <Link
                      href={`/bookings/${g.order_id}?tab=selection`}
                      className="text-ink font-medium after:absolute after:inset-0 hover:underline"
                    >
                      {g.title}
                    </Link>
                    <span className="text-ink-muted text-caption block">{g.client_name}</span>
                  </TableCell>
                  <TableCell>
                    <Badge variant={STATUS[g.status].tone}>{STATUS[g.status].label}</Badge>
                  </TableCell>
                  <TableCell className="hidden text-right tabular-nums sm:table-cell">
                    {g.photo_count}
                  </TableCell>
                  <TableCell className="hidden text-right tabular-nums md:table-cell">
                    {g.selector_count ? `${g.submitted_count} of ${g.selector_count}` : "None"}
                  </TableCell>
                  <TableCell className="hidden tabular-nums md:table-cell">
                    {g.first_event_date ? formatDate(g.first_event_date) : "Not set"}
                  </TableCell>
                  <TableCell className="pr-5 tabular-nums">{formatDate(g.expires_at)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Panel>
      )}
      {list.data ? (
        <Pager offset={offset} pageSize={PAGE} total={list.data.total} onChange={setOffset} />
      ) : null}
    </PageContainer>
  );
}
