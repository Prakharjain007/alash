import type { S } from "@/features/studio-data";
import { formatPaise, whatsappLink } from "@/lib/format";
import { fillTemplate, firstName, templateFor } from "@/lib/message-templates";

/** The ageing columns, oldest last, as the API names them. */
export const AGEING_BUCKETS = [
  { key: "not_due_paise", label: "Not yet due" },
  { key: "d0_30_paise", label: "0–30 days" },
  { key: "d31_60_paise", label: "31–60 days" },
  { key: "d61_90_paise", label: "61–90 days" },
  { key: "d90_plus_paise", label: "90+ days" },
] as const;

export type AgeingKey = (typeof AGEING_BUCKETS)[number]["key"];

export const BASIS_LABEL: Record<S["ReceivableRow"]["basis"], string> = {
  plan: "Payment plan",
  invoice: "Invoice due dates",
  booking: "Due by the first function",
};

/** How overdue a row is, in words: "Not yet due", "12 days overdue". */
export function overdueText(days: number): string {
  if (days <= 0) return "Not yet due";
  return days === 1 ? "1 day overdue" : `${days} days overdue`;
}

/** Badge colour for a row: worse the older its oldest unpaid amount. */
export function overdueVariant(days: number): "neutral" | "warning" | "danger" {
  if (days <= 0) return "neutral";
  return days > 30 ? "danger" : "warning";
}

type Owed = {
  title: string;
  client_name: string;
  phone: string | null;
  charged_paise: number;
  received_paise: number;
  balance: number;
};

/**
 * The studio's payment reminder (Settings, Messages) filled for one booking, as a WhatsApp link the
 * studio opens on its own phone. Nothing is sent by us.
 */
export function reminderLink(
  owed: Owed,
  studio: { name?: string | null; message_templates?: Record<string, string> | null } | undefined,
): string {
  const message = fillTemplate(templateFor(studio?.message_templates, "payment_reminder"), {
    name: firstName(owed.client_name),
    studio: studio?.name,
    booking: owed.title,
    total: formatPaise(owed.charged_paise),
    received: owed.received_paise > 0 ? formatPaise(owed.received_paise) : null,
    balance: formatPaise(owed.balance),
  });
  return owed.phone
    ? whatsappLink(owed.phone, message)
    : `https://wa.me/?text=${encodeURIComponent(message)}`;
}

/** Where a row links: its booking, or the invoice when it isn't on a booking. */
export function receivableHref(row: { order_id: string | null; invoice_id?: string | null }): string {
  if (row.order_id) return `/bookings/${row.order_id}?tab=money`;
  return row.invoice_id ? `/billing/invoices/${row.invoice_id}` : "/billing";
}

/** Percentage change from last to this, or null when there's nothing to compare with. */
export function change(current: number, previous: number): number | null {
  if (previous <= 0) return null;
  return Math.round(((current - previous) / previous) * 100);
}

export function changeText(current: number, previous: number, lastLabel: string): string {
  const pct = change(current, previous);
  if (pct === null) return current > 0 ? `Nothing in ${lastLabel}` : `Same as ${lastLabel}`;
  if (pct === 0) return `Same as ${lastLabel}`;
  return `${pct > 0 ? "Up" : "Down"} ${Math.abs(pct)}% on ${lastLabel}`;
}
