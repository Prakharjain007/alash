"use client";

import { Images, LockKeyhole } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import type { S } from "@/features/studio-data";
import { formatDate } from "@/lib/format";

import { useShares } from "./api";
import { lastDay, plural } from "./local-photos";

/** Shares as rows: cover, title, booking, photo count and how long the link works. */
export function ShareList({ orderId, emptyBody }: { orderId?: string; emptyBody: string }) {
  const shares = useShares(orderId);
  if (shares.isPending) return <RowsSkeleton rows={3} />;
  if (shares.isError) return <ErrorState error={shares.error} onRetry={() => shares.refetch()} />;
  if (shares.data.length === 0)
    return <EmptyState tone="peacock" icon={Images} title="No shares yet" body={emptyBody} />;
  return (
    <Panel flush>
      <ul aria-label="Shares" className="divide-line divide-y">
        {shares.data.map((s) => (
          <ShareRow key={s.id} share={s} showBooking={!orderId} />
        ))}
      </ul>
    </Panel>
  );
}

function ShareRow({ share, showBooking }: { share: S["PhotoShareOut"]; showBooking: boolean }) {
  async function copy() {
    try {
      await navigator.clipboard.writeText(share.link);
      toast.success("Link copied.");
    } catch {
      toast.error("Couldn't copy the link.");
    }
  }
  const preparing = share.photo_count - share.ready_count;
  return (
    <li className="hover:bg-surface-sunken relative flex items-center gap-4 px-5 py-3 transition-colors sm:px-6">
      <span className="bg-surface-sunken border-line grid size-12 shrink-0 place-items-center overflow-hidden rounded-lg border">
        {share.cover_url ? (
          // eslint-disable-next-line @next/next/no-img-element -- signed, already-sized thumbnail
          <img src={share.cover_url} alt="" className="size-full object-cover" loading="lazy" />
        ) : (
          <Images aria-hidden className="text-ink-muted size-5" />
        )}
      </span>
      <div className="min-w-0 flex-1">
        <Link
          href={`/shares/${share.id}`}
          className="text-ink font-medium after:absolute after:inset-0 hover:underline focus-visible:underline"
        >
          {share.title}
        </Link>
        <p className="text-ink-soft truncate text-sm">
          {[
            showBooking ? (share.order_title ?? "No booking") : null,
            plural(share.photo_count, "photo"),
            preparing > 0 ? `${preparing} being prepared` : null,
          ]
            .filter(Boolean)
            .join(" · ")}
        </p>
      </div>
      <div className="hidden shrink-0 items-center gap-2 sm:flex">
        {share.has_pin ? <LockKeyhole aria-label="PIN needed" className="text-ink-muted size-4" /> : null}
        {share.expired ? (
          <Badge variant="danger">Ended</Badge>
        ) : (
          <Badge variant="neutral">Until {formatDate(lastDay(share.expires_at))}</Badge>
        )}
      </div>
      <div className="relative z-10">
        <RowActions
          label={`Actions for ${share.title}`}
          actions={[{ label: "Copy link", onSelect: () => void copy(), disabled: share.expired }]}
        />
      </div>
    </li>
  );
}
