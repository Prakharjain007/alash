import type { S } from "@/features/studio-data";
import { formatDate, formatPaise, whatsappLink } from "@/lib/format";
import { fillTemplate, firstName, templateFor } from "@/lib/message-templates";

type Reminder = S["PaymentReminderOut"];

/** An instalment reminder in the studio's own wording (Settings, Messages: Payment reminder). */
export function reminderMessage(
  saved: Record<string, string> | null | undefined,
  studioName: string | null | undefined,
  r: Reminder,
): string {
  return fillTemplate(templateFor(saved, "payment_reminder"), {
    name: firstName(r.client_name),
    studio: studioName,
    booking: r.order_title,
    balance: formatPaise(r.amount_paise),
    instalment: r.plan_label,
    due: r.due_on ? formatDate(r.due_on) : null,
    upi: r.upi_link,
    link: r.tracking_url,
  });
}

/** wa.me link that opens the draft on the studio's own WhatsApp (free: nothing is sent by us). */
export function reminderHref(r: Reminder, message: string): string {
  return r.phone ? whatsappLink(r.phone, message) : `https://wa.me/?text=${encodeURIComponent(message)}`;
}

export const ANCHOR_LABELS: Record<S["PresetPart"]["anchor"], string> = {
  booking: "Days after the plan is set",
  before_first: "Days before the first function",
  after_last: "Days after the last function",
  delivery: "On delivery (no fixed date)",
};

/** "30 / 40 / 30" from a preset's parts. */
export function presetSplit(parts: { percent: number }[]): string {
  return parts.map((p) => p.percent).join(" / ");
}

/** What a preset's percentages add up to; the API refuses anything but 100. */
export function presetTotal(parts: { percent: number | string }[]): number {
  return parts.reduce((sum, p) => sum + (Number(p.percent) || 0), 0);
}

/** "3 days before, on the day, 3 days after, then weekly twice" for the rule summary. */
export function ruleSummary(rule: { offsets: number[]; weekly_after: number }): string {
  const words = [...rule.offsets]
    .sort((a, b) => a - b)
    .map((d) =>
      d === 0
        ? "on the due date"
        : `${Math.abs(d)} day${Math.abs(d) === 1 ? "" : "s"} ${d < 0 ? "before" : "after"}`,
    );
  const weekly =
    rule.weekly_after > 0
      ? `, then weekly ${rule.weekly_after === 1 ? "once" : rule.weekly_after === 2 ? "twice" : `${rule.weekly_after} times`}`
      : "";
  return `${words.join(", ")}${weekly}`;
}
