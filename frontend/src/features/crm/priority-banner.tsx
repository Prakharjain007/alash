"use client";

import Link from "next/link";

import { Button, buttonVariants } from "@/components/ui/button";
import { useMarkRead, useNotifications } from "@/features/crm/api";

/**
 * The newest unread high-priority alert (Google Drive storage, limits and shared links), above the
 * page until the studio opens or dismisses it. The rest stay in the bell.
 */
export function PriorityBanner() {
  const list = useNotifications();
  const mark = useMarkRead();
  const alerts = (list.data?.items ?? []).filter((n) => n.priority === "high" && !n.read);
  const top = alerts[0];
  if (!top) return null;
  const more = alerts.length - 1;
  return (
    <div
      role="status"
      className="border-warning/25 bg-warning-subtle text-ink flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-lg border px-4 py-3 text-sm"
    >
      <div className="max-w-prose min-w-0">
        <p className="font-semibold">{top.title}</p>
        {top.body ? <p className="text-ink-soft mt-0.5">{top.body}</p> : null}
        {more > 0 ? <p className="text-ink-muted text-caption mt-1">{more} more in notifications</p> : null}
      </div>
      <div className="flex shrink-0 items-center gap-2">
        {top.link ? (
          <Link
            href={top.link}
            onClick={() => mark.mutate(top.id)}
            className={buttonVariants({ variant: "outline", size: "sm" })}
          >
            Open
          </Link>
        ) : null}
        <Button size="sm" variant="ghost" disabled={mark.isPending} onClick={() => mark.mutate(top.id)}>
          Dismiss
        </Button>
      </div>
    </div>
  );
}
