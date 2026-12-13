import type { S } from "@/features/studio-data";
import { parseDate } from "@/lib/format";
import { currentRegion } from "@/lib/region";

/**
 * Pure helpers for the Today page. They only reshape what the API returns (calendar entries,
 * tasks, invoices); no business rules live here.
 */

const DAY_MS = 86_400_000;

function dayNumber(iso: string): number {
  const { year, month, day } = parseDate(iso);
  return Date.UTC(year, month - 1, day) / DAY_MS;
}

/** Whole calendar days from `today` to `iso` (both "YYYY-MM-DD"). */
export function daysBetween(today: string, iso: string): number {
  return dayNumber(iso) - dayNumber(today);
}

/** "Today", "Tomorrow", "In 5 days". */
export function relativeDay(today: string, iso: string): string {
  const days = daysBetween(today, iso);
  if (days === 0) return "Today";
  if (days === 1) return "Tomorrow";
  if (days < 0) return days === -1 ? "Yesterday" : `${-days} days ago`;
  return `In ${days} days`;
}

export function hasNobody(entry: S["CalendarEntry"]): boolean {
  if (entry.tentative) return false; // a query isn't staffed until it's booked
  return entry.staff.length + entry.crew.length === 0;
}

/** Open tasks that are overdue or due within `withinDays`, overdue first, then soonest due. */
/**
 * Every open task, most urgent first: overdue, then by due date, then tasks without a due date.
 * The dashboard shows the top few and links to the rest, so its list always matches the Tasks page.
 */
export function openTasksByUrgency(tasks: S["TaskOut"][]): S["TaskOut"][] {
  return tasks
    .filter((t) => !t.done)
    .sort((a, b) => {
      if (a.overdue !== b.overdue) return a.overdue ? -1 : 1;
      if (!a.due_at || !b.due_at) return a.due_at ? -1 : b.due_at ? 1 : 0;
      return new Date(a.due_at).getTime() - new Date(b.due_at).getTime();
    });
}

/** How urgent a task is, for its badge: overdue, due today, due within a week, later, or undated. */
export function taskUrgency(t: S["TaskOut"], now: Date): "overdue" | "today" | "soon" | "later" | "none" {
  if (t.overdue) return "overdue";
  if (!t.due_at) return "none";
  const due = new Date(t.due_at).getTime();
  const endOfToday = new Date(now);
  endOfToday.setHours(23, 59, 59, 999);
  if (due <= endOfToday.getTime()) return "today";
  return due <= now.getTime() + 7 * DAY_MS ? "soon" : "later";
}

export type UnpaidInvoice = S["InvoiceSummary"] & { balancePaise: number; overdue: boolean };

/** Issued invoices with money still to collect, overdue first, then by due date (undated last). */
export function unpaidInvoices(invoices: S["InvoiceSummary"][], today: string): UnpaidInvoice[] {
  return invoices
    .filter(
      (inv) =>
        inv.status === "issued" &&
        (inv.payment_state === "unpaid" || inv.payment_state === "partial") &&
        inv.total_paise - inv.credited_paise > inv.paid_paise,
    )
    .map((inv) => ({
      ...inv,
      balancePaise: inv.total_paise - inv.credited_paise - inv.paid_paise,
      overdue: inv.due_date !== null && inv.due_date < today,
    }))
    .sort((a, b) => {
      if (a.overdue !== b.overdue) return a.overdue ? -1 : 1;
      const ad = a.due_date ?? "9999-12-31";
      const bd = b.due_date ?? "9999-12-31";
      return ad === bd ? a.issue_date.localeCompare(b.issue_date) : ad.localeCompare(bd);
    });
}

/** "Tuesday, 10 November" in the studio's time zone. */
export function formatLongToday(now: Date, timeZone = currentRegion().timeZone): string {
  return new Intl.DateTimeFormat("en-IN", {
    timeZone,
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(now);
}
