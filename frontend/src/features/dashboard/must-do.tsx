"use client";

import { AlarmClock, ArrowRight, CalendarCheck2, ListTodo, UsersRound, type LucideIcon } from "lucide-react";
import Link from "next/link";

import { NextStep } from "@/components/shared/next-step";
import { TONE_TILE, type Tone } from "@/components/shared/tone";
import { buttonVariants } from "@/components/ui/button-variants";
import type { S } from "@/features/studio-data";
import { formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

import { daysBetween, hasNobody, relativeDay, type UnpaidInvoice } from "./derive";

export type MustDo = {
  key: string;
  icon: LucideIcon;
  tone: Tone;
  title: string;
  body: string;
  href: string;
  action: string;
};

/**
 * What needs the studio, most urgent first, from data the dashboard already has: overdue money,
 * functions in the next week with nobody assigned, then overdue tasks. Only what the person may act on.
 */
export function mustDos({
  today,
  entries,
  unpaid,
  tasks,
  canBook,
}: {
  today: string;
  entries: S["CalendarEntry"][];
  unpaid: UnpaidInvoice[];
  tasks: S["TaskOut"][] | null;
  canBook: boolean;
}): MustDo[] {
  const items: MustDo[] = [];
  const overdue = unpaid.filter((i) => i.overdue);
  if (overdue.length) {
    const total = overdue.reduce((sum, i) => sum + i.balancePaise, 0);
    items.push({
      key: "money",
      icon: AlarmClock,
      tone: "danger",
      title: `Collect ${formatPaise(total)} overdue`,
      body:
        overdue.length === 1
          ? "One invoice is past its due date. Send the family a reminder or record the payment."
          : `${overdue.length} invoices are past their due date. Send reminders or record payments.`,
      href: "/billing",
      action: "See invoices",
    });
  }
  if (canBook) {
    const bare = entries.filter((e) => hasNobody(e) && daysBetween(today, e.event_date) < 7);
    if (bare[0]) {
      items.push({
        key: "crew",
        icon: UsersRound,
        tone: "warning",
        title:
          bare.length === 1
            ? `Assign crew to ${bare[0].function_name}`
            : `Assign crew to ${bare.length} functions this week`,
        body: `${bare[0].order_title}, ${relativeDay(today, bare[0].event_date).toLowerCase()}. Nobody is assigned yet.`,
        href: `/bookings/${bare[0].order_id}`,
        action: "Assign crew",
      });
    }
  }
  const late = (tasks ?? []).filter((t) => !t.done && t.overdue);
  if (late[0]) {
    items.push({
      key: "tasks",
      icon: ListTodo,
      tone: "info",
      title: late.length === 1 ? `Overdue: ${late[0].title}` : `${late.length} tasks are overdue`,
      body: "Finish them or move their due date so reminders stay useful.",
      href: "/tasks",
      action: "Open tasks",
    });
  }
  return items;
}

/** The first must-do as the page's next step; the rest as a short list under it. */
export function MustDoCard({ items }: { items: MustDo[] }) {
  if (items.length === 0)
    return (
      <NextStep
        icon={CalendarCheck2}
        tone="success"
        label="All clear"
        title="Nothing urgent needs you"
        body="No overdue money, every function this week has crew, and no task is late."
      />
    );
  const [first, ...rest] = items;
  return (
    <div className="space-y-3">
      <NextStep
        icon={first.icon}
        tone={first.tone}
        title={first.title}
        body={first.body}
        action={
          <Link href={first.href} className={buttonVariants()}>
            {first.action}
          </Link>
        }
      />
      {rest.length ? (
        <ul aria-label="Also needs you" className="grid gap-3 sm:grid-cols-2">
          {rest.map((item) => (
            <li key={item.key}>
              <Link
                href={item.href}
                className="group bg-surface border-line shadow-card hover-lift focus-visible:ring-ring/50 flex items-center gap-3 rounded-2xl border p-3.5 outline-none focus-visible:ring-3"
              >
                <span
                  aria-hidden
                  className={cn(
                    "flex size-9 shrink-0 items-center justify-center rounded-xl",
                    TONE_TILE[item.tone],
                  )}
                >
                  <item.icon className="size-4" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="text-ink block truncate text-sm font-semibold">{item.title}</span>
                  <span className="text-ink-soft block truncate text-xs">{item.body}</span>
                </span>
                <ArrowRight
                  aria-hidden
                  className="text-ink-muted group-hover:text-rani size-4 shrink-0 transition-colors"
                />
              </Link>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
