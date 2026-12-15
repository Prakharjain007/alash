"use client";

import { Bell } from "lucide-react";
import Link from "next/link";
import { useState, useSyncExternalStore } from "react";

import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import {
  Popover,
  PopoverContent,
  PopoverDescription,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

import { useMarkRead, useNotifications } from "./api";

const WIDE = "(min-width: 64rem)";
function subscribe(change: () => void) {
  const query = window.matchMedia(WIDE);
  query.addEventListener("change", change);
  return () => query.removeEventListener("change", change);
}

/**
 * The in-app notifications bell: selections submitted, enquiries, task reminders, Drive problems.
 * Desktop opens a dropdown beside the bell; phones open a full-height sheet.
 */
export function NotificationBell({ className }: { className?: string }) {
  const [open, setOpen] = useState(false);
  const wide = useSyncExternalStore(
    subscribe,
    () => window.matchMedia(WIDE).matches,
    () => false,
  );
  const list = useNotifications();
  const unread = list.data?.unread ?? 0;
  const button = (
    <Button
      variant="ghost"
      size="icon"
      className={cn("relative", className)}
      aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"}
    />
  );
  const icon = (
    <>
      <Bell className="size-5" />
      {unread ? (
        <span className="bg-champagne text-ink absolute -top-0.5 -right-0.5 min-w-4 rounded-full px-1 text-[10px] leading-4 font-semibold tabular-nums">
          {unread > 99 ? "99+" : unread}
        </span>
      ) : null}
    </>
  );
  if (wide) {
    return (
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger render={button}>{icon}</PopoverTrigger>
        <PopoverContent side="right" align="start" sideOffset={12} className="w-96 gap-0 overflow-hidden p-0">
          <NotificationPanel wide onDone={() => setOpen(false)} />
        </PopoverContent>
      </Popover>
    );
  }
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger render={button}>{icon}</SheetTrigger>
      <SheetContent side="right" className="bg-surface text-ink w-full max-w-sm gap-0 p-0 shadow-md">
        <NotificationPanel onDone={() => setOpen(false)} />
      </SheetContent>
    </Sheet>
  );
}

function NotificationPanel({ wide = false, onDone }: { wide?: boolean; onDone: () => void }) {
  const list = useNotifications();
  const mark = useMarkRead();
  const unread = list.data?.unread ?? 0;
  const Title = wide ? PopoverTitle : SheetTitle;
  const Description = wide ? PopoverDescription : SheetDescription;
  return (
    <>
      <div
        className={cn(
          "border-line flex min-h-14 items-center justify-between gap-3 border-b py-3",
          wide ? "px-5" : "pr-14 pl-5",
        )}
      >
        <div className="min-w-0">
          <Title className="font-display text-xl font-semibold">Notifications</Title>
          <Description className="text-ink-muted text-caption">
            {unread ? `${unread} unread` : "You're all caught up"}
          </Description>
        </div>
        {unread ? (
          <Button
            size="sm"
            variant="ghost"
            state={mark.status}
            disabled={mark.isPending}
            onClick={() => mark.mutate(undefined)}
          >
            Mark all read
          </Button>
        ) : null}
      </div>
      <div className={cn("flex-1 overflow-y-auto", wide && "max-h-[min(28rem,70vh)]")}>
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
                      n.read ? "bg-transparent" : n.priority === "high" ? "bg-rani" : "bg-champagne",
                    )}
                  />
                  <span className="min-w-0 flex-1">
                    <span className={cn("text-ink block text-sm", !n.read && "font-semibold")}>
                      {n.read ? null : <span className="sr-only">Unread: </span>}
                      {n.title}
                    </span>
                    {n.priority === "high" ? (
                      <span className="text-rani-deep text-caption mt-0.5 block font-semibold">
                        Needs attention
                      </span>
                    ) : null}
                    {n.body ? <span className="text-ink-soft mt-0.5 block text-sm">{n.body}</span> : null}
                    <span className="text-ink-muted text-caption mt-1 block">
                      {formatDateTime(n.created_at)}
                    </span>
                  </span>
                </span>
              );
              const onClick = () => {
                if (!n.read) mark.mutate(n.id);
                onDone();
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
    </>
  );
}
