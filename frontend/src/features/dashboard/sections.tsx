"use client";

import {
  Activity,
  ArrowUpRight,
  BellRing,
  ClipboardList,
  Hourglass,
  Images,
  ListTodo,
  Sun,
  Users,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Panel, Section } from "@/components/layout/page";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { TONE_TILE } from "@/components/shared/tone";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import type { useInvoices, useLockStatus } from "@/features/billing/api";
import type { useNotifications } from "@/features/crm/api";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { formatDateTime, formatDisplayName, formatPaise, formatShortDate, formatTime } from "@/lib/format";
import { cn } from "@/lib/utils";

import { relativeDay, taskUrgency, type UnpaidInvoice } from "./derive";

const LIST_ROW = "relative px-5 py-3.5 sm:px-6";
const ROW_LINK = "text-ink font-medium after:absolute after:inset-0 hover:underline underline-offset-4";
const SIDE_LIMIT = 5;

function people(entry: S["CalendarEntry"]) {
  return [...entry.staff, ...entry.crew];
}

/** Whole days from a timestamp until now. */
function daysSince(iso: string) {
  return Math.max(0, Math.floor((Date.now() - Date.parse(iso)) / 86_400_000));
}

function dateLabel(iso: string) {
  const d = formatShortDate(iso);
  return `${d.weekday} ${d.day} ${d.month}`;
}

// --- Today --------------------------------------------------------------------------------

/** One line on the Dashboard about the day, linking to the Today page where the detail lives. */
export function TodayGlance({ todays, next }: { todays: S["CalendarEntry"][]; next?: S["CalendarEntry"] }) {
  return (
    <Panel className="bg-hero flex flex-wrap items-center justify-between gap-3 py-4 sm:py-4">
      <div className="flex min-w-0 items-center gap-3">
        <span
          aria-hidden
          className={cn("flex size-10 shrink-0 items-center justify-center rounded-xl", TONE_TILE.gold)}
        >
          <Sun className="size-5" />
        </span>
        <p className="text-ink min-w-0 text-sm">
          {todays.length > 0 ? (
            <>
              <span className="font-semibold">
                {todays.length} {todays.length === 1 ? "shoot" : "shoots"} today:
              </span>{" "}
              {todays
                .slice(0, 3)
                .map((e) => `${e.function_name} (${formatDisplayName(e.order_title)})`)
                .join(", ")}
              {todays.length > 3 ? ` and ${todays.length - 3} more` : ""}.
            </>
          ) : next ? (
            <>
              <span className="font-semibold">No shoots today.</span> Next up: {next.function_name},{" "}
              {formatDisplayName(next.order_title)} on {dateLabel(next.event_date)}.
            </>
          ) : (
            <span className="font-semibold">Nothing booked in the next 45 days.</span>
          )}
        </p>
      </div>
      {/* With nothing booked, Today would be empty too, so no link (the sidebar has it anyway). */}
      {todays.length > 0 || next ? (
        <Link href="/today" className={buttonVariants({ variant: "outline", size: "sm" })}>
          Open Today
        </Link>
      ) : null}
    </Panel>
  );
}

export function TodaySection({
  today,
  entries,
  next,
}: {
  today: string;
  entries: S["CalendarEntry"][];
  next?: S["CalendarEntry"];
}) {
  return (
    <Section icon={Sun} id="today" title="Shoots today">
      {entries.length === 0 ? (
        <Panel>
          <p className="text-ink font-medium">No shoots today.</p>
          <p className="text-ink-soft mt-1 text-sm">
            {next ? (
              <>
                Next up:{" "}
                <Link href={`/bookings/${next.order_id}`} className="text-ink underline underline-offset-4">
                  {next.function_name}, {formatDisplayName(next.order_title)}
                </Link>{" "}
                on {dateLabel(next.event_date)} ({relativeDay(today, next.event_date).toLowerCase()}).
              </>
            ) : (
              "Nothing is booked in the next 45 days."
            )}
          </p>
        </Panel>
      ) : (
        <Panel flush className="border-champagne/60">
          <ul className="divide-line divide-y" aria-label="Today's functions">
            {entries.map((e) => {
              const crew = people(e);
              return (
                <li
                  key={e.function_id}
                  className={cn(
                    LIST_ROW,
                    "hover:bg-paper grid gap-x-6 gap-y-1 py-4 sm:grid-cols-[7rem_minmax(0,1fr)_auto]",
                  )}
                >
                  <p className="font-display text-ink text-2xl leading-8 font-semibold tabular-nums">
                    {formatTime(e.start_time) || (
                      <span className="text-ink-muted text-sm font-normal">Time not set</span>
                    )}
                  </p>
                  <div className="min-w-0">
                    <Link href={`/bookings/${e.order_id}`} className={ROW_LINK}>
                      {e.function_name}: {formatDisplayName(e.order_title)}
                    </Link>{" "}
                    {e.tentative ? <Badge variant="warning">Tentative</Badge> : null}
                    <p className="text-ink-soft text-sm">
                      {[e.end_time ? `Until ${formatTime(e.end_time)}` : "", e.venue]
                        .filter(Boolean)
                        .join(", ") || "Venue not set"}
                    </p>
                  </div>
                  <div className="text-sm sm:max-w-64 sm:self-center sm:text-right">
                    {crew.length === 0 ? (
                      <Badge variant="warning">Nobody assigned yet</Badge>
                    ) : (
                      <p className="text-ink-soft">{crew.join(", ")}</p>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </Panel>
      )}
    </Section>
  );
}

// --- Upcoming weddings --------------------------------------------------------------------

// --- Needs attention ----------------------------------------------------------------------

function TaskUrgencyBadge({ task }: { task: S["TaskOut"] }) {
  const urgency = taskUrgency(task, new Date());
  if (urgency === "overdue") return <Badge variant="danger">Overdue</Badge>;
  if (urgency === "today") return <Badge variant="warning">Due today</Badge>;
  if (urgency === "soon") return <Badge variant="info">This week</Badge>;
  if (urgency === "later") return <Badge variant="neutral">Later</Badge>;
  return <Badge variant="neutral">No due date</Badge>;
}

/**
 * Two clearly labelled groups: open tasks (most urgent first, the same list as the Tasks page) and
 * functions in the next two weeks that nobody is covering (each links to its booking).
 */
export function NeedsAttention({
  tasks,
  tasksError,
  onRetryTasks,
  showTasks,
  uncovered,
  stalled,
  nextSteps,
}: {
  tasks: S["TaskOut"][] | undefined;
  tasksError: unknown;
  onRetryTasks: () => void;
  showTasks: boolean;
  uncovered: S["CalendarEntry"][] | null;
  /** Selections with no new pick for a week; null hides the group (no gallery access). */
  stalled?: S["StalledSelection"][] | null;
  /** The next thing to do per open booking; null hides the group (no studio-wide booking access). */
  nextSteps?: S["NextStep"][] | null;
}) {
  const shownTasks = (tasks ?? []).slice(0, SIDE_LIMIT);
  const shownUncovered = (uncovered ?? []).slice(0, 3);
  const loadingTasks = showTasks && !tasks && !tasksError;
  return (
    <Section id="attention" icon={BellRing} title="Needs attention">
      {nextSteps && nextSteps.length > 0 ? (
        <AttentionGroup icon={ClipboardList} title="Next steps" count={nextSteps.length} action={null}>
          <ul className="divide-line divide-y" aria-label="Next steps">
            {nextSteps.slice(0, SIDE_LIMIT).map((s) => (
              <li
                key={s.order_id}
                className={cn(
                  LIST_ROW,
                  "group/action hover:bg-champagne-subtle/45 focus-within:bg-champagne-subtle/45 transition-colors",
                )}
              >
                <Link
                  href={`/bookings/${s.order_id}?tab=${s.tab}`}
                  className={cn(
                    ROW_LINK,
                    "inline-flex items-start gap-1.5 font-bold wrap-anywhere focus-visible:underline",
                  )}
                >
                  {s.label}
                  <ArrowUpRight
                    className="text-burgundy mt-0.5 size-3.5 shrink-0 motion-safe:transition-transform motion-safe:duration-200 motion-safe:ease-[cubic-bezier(.22,1.7,.45,1)] motion-safe:group-hover/action:translate-x-0.5 motion-safe:group-hover/action:-translate-y-0.5 motion-safe:group-active/action:scale-90"
                    aria-hidden
                  />
                </Link>
                <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
                  {s.late ? <Badge variant="warning">Late</Badge> : null}
                  <span className="text-ink-soft">{s.title}</span>
                </div>
              </li>
            ))}
            {nextSteps.length > SIDE_LIMIT ? (
              <li className="text-ink-soft px-5 py-3 text-sm sm:px-6">
                {nextSteps.length - SIDE_LIMIT} more bookings have a next step.
              </li>
            ) : null}
          </ul>
        </AttentionGroup>
      ) : null}
      {showTasks ? (
        <AttentionGroup
          icon={ListTodo}
          title="Open tasks"
          count={tasks?.length}
          action={
            tasks && tasks.length > 0 ? (
              <Link href="/tasks" className="text-burgundy text-sm font-medium hover:underline">
                See all {tasks.length}
              </Link>
            ) : (
              <Link href="/tasks" className="text-burgundy text-sm font-medium hover:underline">
                Add a task
              </Link>
            )
          }
        >
          {tasksError ? <ErrorState error={tasksError} onRetry={onRetryTasks} /> : null}
          {loadingTasks ? <RowsSkeleton rows={2} /> : null}
          {tasks && tasks.length === 0 ? (
            <p className="text-ink-soft px-5 py-3.5 text-sm sm:px-6">No open tasks.</p>
          ) : null}
          {shownTasks.length > 0 ? (
            <ul className="divide-line divide-y" aria-label="Open tasks">
              {shownTasks.map((t) => (
                <li
                  key={t.id}
                  className={cn(
                    LIST_ROW,
                    "group/action hover:bg-champagne-subtle/45 focus-within:bg-champagne-subtle/45 transition-colors",
                  )}
                >
                  <Link
                    href={t.client_id ? `/clients/${t.client_id}` : "/tasks"}
                    className={cn(
                      ROW_LINK,
                      "inline-flex items-start gap-1.5 font-bold wrap-anywhere focus-visible:underline",
                    )}
                  >
                    {t.title}
                    <ArrowUpRight
                      className="text-burgundy mt-0.5 size-3.5 shrink-0 motion-safe:transition-transform motion-safe:duration-200 motion-safe:ease-[cubic-bezier(.22,1.7,.45,1)] motion-safe:group-hover/action:translate-x-0.5 motion-safe:group-hover/action:-translate-y-0.5 motion-safe:group-active/action:scale-90"
                      aria-hidden
                    />
                  </Link>
                  <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
                    <TaskUrgencyBadge task={t} />
                    {t.due_at ? (
                      <span className="text-ink-soft tabular-nums">Due {formatDateTime(t.due_at)}</span>
                    ) : null}
                  </div>
                  {t.client_name || t.order_title ? (
                    <p className="text-ink-muted text-caption mt-1">
                      {[t.client_name, t.order_title].filter(Boolean).join(", ")}
                    </p>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : null}
        </AttentionGroup>
      ) : null}

      {uncovered ? (
        <AttentionGroup
          icon={Users}
          title="Functions without crew"
          count={uncovered.length}
          action={
            <Link href="/calendar" className="text-burgundy text-sm font-medium hover:underline">
              Calendar
            </Link>
          }
        >
          {uncovered.length === 0 ? (
            <p className="text-ink-soft px-5 py-3.5 text-sm sm:px-6">
              Every function in the next two weeks has someone assigned.
            </p>
          ) : (
            <ul className="divide-line divide-y" aria-label="Functions without crew">
              {shownUncovered.map((e) => (
                <li
                  key={e.function_id}
                  className={cn(
                    LIST_ROW,
                    "group/action hover:bg-champagne-subtle/45 focus-within:bg-champagne-subtle/45 transition-colors",
                  )}
                >
                  <Link
                    href={`/bookings/${e.order_id}`}
                    className={cn(
                      ROW_LINK,
                      "inline-flex items-start gap-1.5 font-bold wrap-anywhere focus-visible:underline",
                    )}
                  >
                    {e.function_name}: {formatDisplayName(e.order_title)}
                    <ArrowUpRight
                      className="text-burgundy mt-0.5 size-3.5 shrink-0 motion-safe:transition-transform motion-safe:duration-200 motion-safe:ease-[cubic-bezier(.22,1.7,.45,1)] motion-safe:group-hover/action:translate-x-0.5 motion-safe:group-hover/action:-translate-y-0.5 motion-safe:group-active/action:scale-90"
                      aria-hidden
                    />
                  </Link>
                  <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
                    <Badge variant="warning">Nobody assigned yet</Badge>
                    <span className="text-ink-soft">{dateLabel(e.event_date)}</span>
                  </div>
                  <p className="text-ink-muted text-caption mt-1">Open the booking to assign crew or team.</p>
                </li>
              ))}
              {uncovered.length > shownUncovered.length ? (
                <li className="text-ink-soft px-5 py-3 text-sm sm:px-6">
                  {uncovered.length - shownUncovered.length} more in the next two weeks.
                </li>
              ) : null}
            </ul>
          )}
        </AttentionGroup>
      ) : null}

      {stalled && stalled.length > 0 ? (
        <AttentionGroup icon={Images} title="Selections gone quiet" count={stalled.length} action={null}>
          <ul className="divide-line divide-y" aria-label="Selections gone quiet">
            {stalled.slice(0, SIDE_LIMIT).map((s) => (
              <li
                key={`${s.order_id}-${s.selector_name}`}
                className={cn(
                  LIST_ROW,
                  "group/action hover:bg-champagne-subtle/45 focus-within:bg-champagne-subtle/45 transition-colors",
                )}
              >
                <Link
                  href={`/bookings/${s.order_id}`}
                  className={cn(
                    ROW_LINK,
                    "inline-flex items-start gap-1.5 font-bold wrap-anywhere focus-visible:underline",
                  )}
                >
                  {s.selector_name}: {s.gallery_title}
                  <ArrowUpRight
                    className="text-burgundy mt-0.5 size-3.5 shrink-0 motion-safe:transition-transform motion-safe:duration-200 motion-safe:ease-[cubic-bezier(.22,1.7,.45,1)] motion-safe:group-hover/action:translate-x-0.5 motion-safe:group-hover/action:-translate-y-0.5 motion-safe:group-active/action:scale-90"
                    aria-hidden
                  />
                </Link>
                <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
                  <Badge variant="warning">Quiet for {daysSince(s.last_activity_at)} days</Badge>
                  <span className="text-ink-soft tabular-nums">{s.picked} picked so far</span>
                </div>
                <p className="text-ink-muted text-caption mt-1">
                  Open the booking to resend their link or a reminder.
                </p>
              </li>
            ))}
          </ul>
        </AttentionGroup>
      ) : null}
    </Section>
  );
}

/** One labelled group inside "Needs attention": heading with count, then its rows, in one card. */
function AttentionGroup({
  icon: Icon,
  title,
  count,
  action,
  children,
}: {
  icon: LucideIcon;
  title: string;
  count: number | undefined;
  action: ReactNode;
  children: ReactNode;
}) {
  return (
    <Panel flush>
      <div className="border-line bg-paper flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b px-4 py-2.5 sm:px-5">
        <h3 className="text-ink text-subsection flex min-w-0 items-center gap-2 font-bold">
          <span className="bg-rani-subtle text-rani-deep grid size-7 shrink-0 place-items-center rounded-lg">
            <Icon className="size-4" aria-hidden />
          </span>
          <span>{title}</span>
          {count !== undefined ? (
            <span className="bg-surface-sunken text-burgundy rounded-full px-2 py-0.5 text-xs font-bold tabular-nums">
              {count}
            </span>
          ) : null}
        </h3>
        {action}
      </div>
      {children}
    </Panel>
  );
}

// --- Unpaid invoices ----------------------------------------------------------------------

/** Money still to collect. Respects the billing passcode: nothing is fetched while billing is locked. */
export function UnpaidInvoices({
  lock,
  invoices,
  unpaid,
  today,
  showClients,
}: {
  lock: ReturnType<typeof useLockStatus>;
  invoices: ReturnType<typeof useInvoices>;
  unpaid: UnpaidInvoice[];
  today: string;
  showClients: boolean;
}) {
  const locked =
    (lock.data && lock.data.passcode_set && !lock.data.unlocked_until) ||
    (invoices.error instanceof ApiError && invoices.error.code === "billing_locked");
  const shown = unpaid.slice(0, SIDE_LIMIT);
  return (
    <Section
      icon={Hourglass}
      id="unpaid"
      title="Unpaid invoices"
      actions={
        <Link href="/billing/invoices" className={buttonVariants({ variant: "ghost", size: "sm" })}>
          All invoices
        </Link>
      }
    >
      {lock.isPending ? <RowsSkeleton rows={2} /> : null}
      {lock.isError ? <ErrorState error={lock.error} onRetry={() => lock.refetch()} /> : null}
      {locked ? (
        <Panel>
          <p className="text-ink font-medium">Billing is locked</p>
          <p className="text-ink-soft mt-1 text-sm">
            <Link href="/billing" className="text-ink underline underline-offset-4">
              Unlock billing
            </Link>{" "}
            to see what clients still owe.
          </p>
        </Panel>
      ) : (
        <>
          {invoices.isPending && !lock.isPending && !lock.isError ? <RowsSkeleton rows={3} /> : null}
          {invoices.isError ? <ErrorState error={invoices.error} onRetry={() => invoices.refetch()} /> : null}
          {invoices.data && shown.length === 0 ? (
            <Panel>
              <p className="text-ink-soft text-sm">Every issued invoice is paid.</p>
            </Panel>
          ) : null}
          {shown.length > 0 ? (
            <Panel flush>
              <ul className="divide-line divide-y" aria-label="Unpaid invoices">
                {shown.map((inv) => (
                  <li key={inv.id} className={cn(LIST_ROW, "hover:bg-paper")}>
                    <div className="flex items-baseline justify-between gap-4">
                      <Link href={`/billing/invoices/${inv.id}`} className={cn(ROW_LINK, "min-w-0 truncate")}>
                        {showClients ? inv.client_name : inv.number}
                      </Link>
                      <span className="text-ink shrink-0 text-sm font-medium tabular-nums">
                        {formatPaise(inv.balancePaise)}
                      </span>
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
                      {inv.overdue ? (
                        <Badge variant="danger">Overdue</Badge>
                      ) : inv.payment_state === "partial" ? (
                        <Badge variant="warning">Part paid</Badge>
                      ) : (
                        <Badge variant="neutral">Unpaid</Badge>
                      )}
                      <span className="text-ink-soft tabular-nums">
                        {showClients ? `${inv.number}, ` : ""}
                        {inv.due_date
                          ? `due ${relativeDay(today, inv.due_date).toLowerCase()}`
                          : "no due date"}
                      </span>
                    </div>
                  </li>
                ))}
              </ul>
            </Panel>
          ) : null}
          {unpaid.length > shown.length ? (
            <p className="text-ink-soft text-sm">{unpaid.length - shown.length} more unpaid invoices.</p>
          ) : null}
          {invoices.data && invoices.data.total > invoices.data.items.length ? (
            <p className="text-ink-muted text-caption">
              Checked your latest {invoices.data.items.length} invoices. Older ones are in Billing.
            </p>
          ) : null}
        </>
      )}
    </Section>
  );
}

// --- Recent activity ----------------------------------------------------------------------

/** Latest in-app notifications: selections submitted, enquiries, task reminders, exports. */
export function RecentActivity({ list }: { list: ReturnType<typeof useNotifications> }) {
  const items = (list.data?.items ?? []).slice(0, SIDE_LIMIT);
  const unread = list.data?.unread ?? 0;
  return (
    <Section
      icon={Activity}
      id="activity"
      title="Recent activity"
      description={unread ? `${unread} unread` : undefined}
    >
      {list.isPending ? <RowsSkeleton rows={3} /> : null}
      {list.isError ? <ErrorState error={list.error} onRetry={() => list.refetch()} /> : null}
      {list.data && items.length === 0 ? (
        <Panel>
          <p className="text-ink-soft text-sm">
            Submitted selections, enquiries and task reminders will show up here.
          </p>
        </Panel>
      ) : null}
      {items.length > 0 ? (
        <Panel flush>
          <ul className="divide-line divide-y" aria-label="Recent activity">
            {items.map((n) => (
              <li key={n.id} className={cn(LIST_ROW, n.link && "hover:bg-paper")}>
                <p className={cn("text-ink text-sm", !n.read && "font-semibold")}>
                  {n.read ? null : <span className="sr-only">Unread: </span>}
                  {n.link ? (
                    <Link
                      href={n.link}
                      className="underline-offset-4 after:absolute after:inset-0 hover:underline"
                    >
                      {n.title}
                    </Link>
                  ) : (
                    n.title
                  )}
                </p>
                <p className="text-ink-muted text-caption mt-1">{formatDateTime(n.created_at)}</p>
              </li>
            ))}
          </ul>
        </Panel>
      ) : null}
    </Section>
  );
}
