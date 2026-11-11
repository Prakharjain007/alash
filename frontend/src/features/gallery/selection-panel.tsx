"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { Panel } from "@/components/layout/page";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { NativeSelect } from "@/components/ui/native-select";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

import { galleryKeys } from "./api";

const MARK_LABEL: Record<S["Mark"], string> = {
  selected: "Selected",
  important: "Important",
  removed: "Remove",
};

type Filter = "all" | "important" | "removed" | "disagree" | "comments";

const FILTERS: { value: Filter; label: string }[] = [
  { value: "all", label: "Every marked photo" },
  { value: "important", label: "Marked important" },
  { value: "removed", label: "Marked remove" },
  { value: "disagree", label: "Selectors disagree" },
  { value: "comments", label: "With comments" },
];

function marked(p: S["PhotoPicks"]) {
  return p.picks.filter((x) => x.mark);
}

function matches(p: S["PhotoPicks"], f: Filter): boolean {
  const picks = marked(p);
  if (f === "important") return picks.some((x) => x.mark === "important");
  if (f === "removed") return picks.some((x) => x.mark === "removed");
  if (f === "comments") return p.picks.some((x) => x.comment);
  if (f === "disagree") {
    const keep = picks.some((x) => x.mark !== "removed");
    return keep && picks.some((x) => x.mark === "removed");
  }
  return picks.length > 0 || p.picks.some((x) => x.comment);
}

/** Where the selection stands: who has submitted and how many photos are in. */
export function SelectionProgress({
  g,
  picks,
}: {
  g: S["GalleryOut"];
  picks: S["PhotoPicks"][] | undefined;
}) {
  const submitted = g.selectors.filter((s) => s.submitted_at).length;
  const kept = picks?.filter((p) => marked(p).some((x) => x.mark !== "removed")).length;
  const important = picks?.filter((p) => marked(p).some((x) => x.mark === "important")).length;
  const removed = picks?.filter((p) => marked(p).some((x) => x.mark === "removed")).length;
  const closed = g.selection_deadline && new Date(g.selection_deadline) < new Date();
  return (
    <StatGroup>
      <Stat
        label="Submitted"
        value={`${submitted} of ${g.selectors.length}`}
        featured
        hint={
          submitted === g.selectors.length && g.selectors.length > 0
            ? "Everyone has finished"
            : "Still choosing"
        }
      />
      <Stat
        label="Photos picked"
        value={kept ?? "…"}
        hint={g.pick_limit ? `Package allows ${g.pick_limit} per selector` : "No pick limit"}
      />
      <Stat label="Marked important" value={important ?? "…"} />
      <Stat
        label="Marked remove"
        value={removed ?? "…"}
        hint="Web copies are deleted after selection closes"
      />
      <Stat
        label={closed ? "Closed on" : "Closes on"}
        value={g.selection_deadline ? formatDate(g.selection_deadline) : "No deadline"}
        tone={closed ? "warning" : "default"}
      />
    </StatGroup>
  );
}

export function usePicks(orderId: string) {
  return useQuery({
    queryKey: galleryKeys.picks(orderId),
    queryFn: () =>
      call(api.GET("/api/v1/galleries/orders/{order_id}/picks", { params: { path: { order_id: orderId } } })),
    // selectors pick on their phones while the studio watches: keep the view current
    refetchInterval: 30_000,
    refetchOnWindowFocus: true,
  });
}

/** Every selector's marks side by side, for building the album. */
export function MergedPicks({ orderId, picks }: { orderId: string; picks: ReturnType<typeof usePicks> }) {
  const [filter, setFilter] = useState<Filter>("all");
  if (picks.isPending) return <RowsSkeleton rows={3} />;
  if (picks.isError) return <ErrorState error={picks.error} onRetry={() => picks.refetch()} />;
  const rows = picks.data.filter((p) => matches(p, filter));
  const any = picks.data.some((p) => matches(p, "all"));
  if (!any)
    return (
      <EmptyState
        title="Nothing picked yet"
        body="Marks appear here as soon as anyone starts choosing. Send the selectors their links from the list above."
      />
    );
  return (
    <div className="space-y-4" data-order={orderId}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <NativeSelect
          aria-label="Show photos"
          className="w-auto"
          value={filter}
          onChange={(e) => setFilter(e.target.value as Filter)}
        >
          {FILTERS.map((f) => (
            <option key={f.value} value={f.value}>
              {f.label}
            </option>
          ))}
        </NativeSelect>
        <p className="text-ink-soft text-sm tabular-nums">
          {rows.length} {rows.length === 1 ? "photo" : "photos"}
        </p>
      </div>
      {rows.length === 0 ? (
        <Panel>
          <p className="text-ink-soft text-sm">No photo matches this filter.</p>
        </Panel>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3" aria-label="Merged picks">
          {rows.map((p) => (
            <li
              key={p.photo_id}
              className="bg-surface border-line shadow-card flex gap-3 overflow-hidden rounded-2xl border p-3"
            >
              {p.thumb_url ? (
                // eslint-disable-next-line @next/next/no-img-element -- signed, short-lived URL from the API
                <img
                  src={p.thumb_url}
                  alt=""
                  loading="lazy"
                  className="bg-surface-sunken size-20 shrink-0 rounded-lg object-cover"
                />
              ) : (
                <div className="bg-surface-sunken size-20 shrink-0 rounded-lg" aria-hidden />
              )}
              <div className="min-w-0 space-y-1.5">
                <p className="text-ink truncate text-sm font-medium" title={p.filename}>
                  {p.filename}
                </p>
                <ul className="space-y-1">
                  {p.picks
                    .filter((x) => x.mark || x.comment)
                    .map((x) => (
                      <li key={x.selector_id} className="text-caption flex flex-wrap items-center gap-x-1.5">
                        <span
                          className="size-2 shrink-0 rounded-full"
                          style={{ background: x.color }}
                          aria-hidden
                        />
                        <span className="text-ink-soft">{x.selector_name}:</span>
                        <span
                          className={cn(
                            "font-medium",
                            x.mark === "removed"
                              ? "text-danger"
                              : x.mark === "important"
                                ? "text-burgundy"
                                : "text-ink",
                          )}
                        >
                          {x.mark ? MARK_LABEL[x.mark] : "Comment"}
                        </span>
                        {x.comment ? (
                          <span className="text-ink-soft w-full truncate">“{x.comment}”</span>
                        ) : null}
                      </li>
                    ))}
                </ul>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
