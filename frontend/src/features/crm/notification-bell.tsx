"use client";

import { Bell } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

import { useMarkRead, useNotifications } from "./api";

/** The in-app notifications bell: selections submitted, enquiries, task reminders, Drive problems. */
export function NotificationBell({ className }: { className?: string }) {
  const [open, setOpen] = useState(false);
  const list = useNotifications();
  const mark = useMarkRead();
  const unread = list.data?.unread ?? 0;
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger
        render={
          <Button
            variant="ghost"
            size="icon"
            className={cn("relative", className)}
            aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"}
          />
        }
      >
        <Bell className="size-5" />
        {unread ? (
          <span className="bg-champagne text-ink absolute -top-0.5 -right-0.5 min-w-4 rounded-full px-1 text-[10px] leading-4 font-semibold tabular-nums">
            {unread > 99 ? "99+" : unread}
          </span>
        ) : null}
      </SheetTrigger>
      <SheetContent side="right" className="bg-surface text-ink w-full max-w-sm gap-0 p-0 shadow-md">
        <div className="border-line flex min-h-14 items-center justify-between gap-3 border-b py-3 pr-14 pl-5">
          <div className="min-w-0">
            <SheetTitle>Notifications</SheetTitle>
            <SheetDescription className="text-ink-muted text-caption">
              {unread ? `${unread} unread` : "You're all caught up"}
            </SheetDescription>
          </div>
          {unread ? (
            <Button
              size="sm"
              variant="ghost"
              disabled={mark.isPending}
              onClick={() => mark.mutate(undefined)}
            >
              Mark all read
            </Button>
          ) : null}
        </div>
        <div className="flex-1 overflow-y-auto">
          {list.isPending ? (
            <div className="p-4">
              <RowsSkeleton rows={4} />
            </div>
          ) : null}
          {list.isError ? (
            <div className="p-4">
              <ErrorState error={list.error} onRetry={() => list.refetch()} />
            </div>
          ) : null}
          {list.data?.items.length === 0 ? (
            <div className="px-5 py-12 text-center">
              <p className="text-ink font-medium">Nothing new</p>
              <p className="text-ink-soft mt-1 text-sm">
                Submitted selections, enquiries and task reminders show up here.
              </p>
            </div>
          ) : null}
          {list.data && list.data.items.length > 0 ? (
            <ul className="divide-line divide-y">
              {list.data.items.map((n) => {
                const body = (
                  <span className="flex gap-3">
                    <span
                      aria-hidden
                      className={cn(
                        "mt-1.5 size-2 shrink-0 rounded-full",
                        n.read ? "bg-transparent" : "bg-champagne",
                      )}
                    />
                    <span className="min-w-0 flex-1">
                      <span className={cn("text-ink block text-sm", !n.read && "font-semibold")}>
                        {n.read ? null : <span className="sr-only">Unread: </span>}
                        {n.title}
                      </span>
                      {n.body ? <span className="text-ink-soft mt-0.5 block text-sm">{n.body}</span> : null}
                      <span className="text-ink-muted text-caption mt-1 block">
                        {formatDateTime(n.created_at)}
                      </span>
                    </span>
                  </span>
                );
                const onClick = () => {
                  if (!n.read) mark.mutate(n.id);
                  setOpen(false);
                };
                const rowClass = cn(
                  "hover:bg-surface-sunken block w-full px-5 py-3 text-left focus-visible:outline-none focus-visible:bg-surface-sunken",
                  !n.read && "bg-champagne-subtle/60",
                );
                return (
                  <li key={n.id}>
                    {n.link ? (
                      <Link href={n.link} onClick={onClick} className={rowClass}>
                        {body}
                      </Link>
                    ) : (
                      <button type="button" onClick={onClick} className={rowClass}>
                        {body}
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
          ) : null}
        </div>
      </SheetContent>
    </Sheet>
  );
}
