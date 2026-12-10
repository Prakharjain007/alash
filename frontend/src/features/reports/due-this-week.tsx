"use client";

import { Wallet } from "lucide-react";
import Link from "next/link";

import { Panel } from "@/components/layout/page";
import { TONE_TILE } from "@/components/shared/tone";
import { useLockStatus } from "@/features/billing/api";
import { formatDate, formatPaise } from "@/lib/format";

import { RemindLink, useReceivables } from "./finance-reports";
import { receivableHref } from "./receivables";

/**
 * Today's money nudge: instalments and invoices that fall due in the next seven days, each with a
 * one-tap WhatsApp reminder. Shown only to people who manage billing, and only while billing is
 * unlocked (it never asks for the passcode on Today).
 */
export function DueThisWeek({ enabled }: { enabled: boolean }) {
  const lock = useLockStatus(enabled);
  const open =
    lock.data !== undefined &&
    (!lock.data.passcode_set ||
      (lock.data.unlocked_until !== null && lock.data.unlocked_until > new Date().toISOString()));
  const q = useReceivables(enabled && open);
  const due = q.data?.due_this_week ?? [];
  if (!open || due.length === 0) return null;
  return (
    <Panel flush>
      <div className="border-line bg-paper flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b px-4 py-2.5 sm:px-5">
        <h3 className="text-ink text-subsection flex min-w-0 items-center gap-2 font-bold">
          <span className={`${TONE_TILE.gold} grid size-7 shrink-0 place-items-center rounded-lg`}>
            <Wallet className="size-4" aria-hidden />
          </span>
          <span>Due this week</span>
          <span className="text-ink-soft text-sm font-semibold tabular-nums">
            {formatPaise(q.data?.due_this_week_paise ?? 0)}
          </span>
        </h3>
        <Link
          href="/billing/reports?tab=receivables"
          className="text-burgundy text-sm font-medium hover:underline"
        >
          Who owes what
        </Link>
      </div>
      <ul className="divide-line divide-y" aria-label="Due this week">
        {due.slice(0, 5).map((d) => (
          <li
            key={`${d.order_id ?? d.invoice_id}-${d.due_on}-${d.label}`}
            className="flex items-center gap-3 px-4 py-3 sm:px-5"
          >
            <div className="min-w-0 flex-1">
              <Link
                href={receivableHref(d)}
                className="text-ink block truncate text-sm font-medium hover:underline"
              >
                {d.title}
              </Link>
              <p className="text-ink-soft text-caption truncate">
                {d.label} · due <span className="font-semibold">{formatDate(d.due_on)}</span>
              </p>
            </div>
            <span className="text-ink text-sm font-semibold tabular-nums">{formatPaise(d.amount_paise)}</span>
            <RemindLink
              compact
              owed={{
                title: d.title,
                client_name: d.client_name,
                phone: d.phone,
                charged_paise: d.charged_paise,
                received_paise: d.received_paise,
                balance: d.amount_paise,
              }}
            />
          </li>
        ))}
      </ul>
    </Panel>
  );
}
