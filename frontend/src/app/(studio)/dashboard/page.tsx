"use client";

import { CalendarDays, IndianRupee, ListChecks, UserRoundX } from "lucide-react";
import Link from "next/link";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { Stat, StatGroup } from "@/components/shared/stat";
import { ErrorState, RowsSkeleton, StatsSkeleton } from "@/components/shared/states";
import { buttonVariants } from "@/components/ui/button";
import { QuickGallery } from "@/features/bookings/quick-gallery";
import { useCan } from "@/features/auth/me-context";
import { useInvoices, useLockStatus, useSummary } from "@/features/billing/api";
import { useNotifications, useTasks } from "@/features/crm/api";
import { GetStarted } from "@/features/dashboard/get-started";
import { MustDoCard, mustDos } from "@/features/dashboard/must-do";
import { DashboardTrends } from "@/features/dashboard/trends";
import { daysBetween, formatLongToday, hasNobody, unpaidInvoices } from "@/features/dashboard/derive";
import { RecentActivity, TodayGlance, UnpaidInvoices } from "@/features/dashboard/sections";
import { useCalendar } from "@/features/studio-data";
import { formatPaise, toIsoDate } from "@/lib/format";

const WINDOW_DAYS = 45;

/**
 * Dashboard: the studio's landing page and overview ("how is the studio doing"). Today's functions lead, then a few headline figures, upcoming
 * weddings, and the lists that need action. Each block appears only for roles that may see it:
 * money with `finance.read` (and only while billing is unlocked), tasks and activity with
 * `clients.read`, crew gaps with `bookings.write`.
 */
export default function DashboardPage() {
  const can = useCan();
  const now = new Date();
  const today = toIsoDate(now);
  const end = toIsoDate(new Date(now.getFullYear(), now.getMonth(), now.getDate() + WINDOW_DAYS));

  const canBook = can("bookings.write");
  const canClients = can("clients.read");
  const canFinance = can("finance.read");

  const calendar = useCalendar(today, end);
  const tasks = useTasks({}, canClients);
  const notifications = useNotifications();
  const lock = useLockStatus(canFinance);
  const billingOpen = Boolean(
    canFinance && lock.data && (!lock.data.passcode_set || lock.data.unlocked_until),
  );
  // Outstanding is all-time; the range only matters for the other summary figures we don't show.
  const summary = useSummary(today, today, billingOpen);
  const invoices = useInvoices({ limit: 100 }, billingOpen);

  const entries = calendar.data ?? [];
  const todays = entries.filter((e) => e.event_date === today);
  const later = entries.filter((e) => e.event_date > today);
  const thisWeek = entries.filter((e) => daysBetween(today, e.event_date) < 7);
  const weddingsThisWeek = new Set(thisWeek.map((e) => e.order_id)).size;
  const openTasks = tasks.data?.filter((t) => !t.done) ?? [];
  const overdueTasks = openTasks.filter((t) => t.overdue).length;
  const unpaid = invoices.data ? unpaidInvoices(invoices.data.items, today) : [];
  const overdueInvoices = unpaid.filter((i) => i.overdue).length;
  // The next step waits for every list it reads, so it never flips from "All clear" to a warning.
  const ready = Boolean(calendar.data && (!billingOpen || invoices.data) && (!canClients || tasks.data));

  return (
    <PageContainer>
      <PageHeader
        eyebrow={formatLongToday(now)}
        assistant={{ area: "dashboard" }}
        title="Dashboard"
        description="How the studio is doing: this week's shoots, money to collect and what needs you."
        actions={
          canBook ? (
            <>
              <QuickGallery />
              <Link href="/bookings/new" className={buttonVariants()}>
                New booking
              </Link>
            </>
          ) : null
        }
      />

      <GetStarted />

      {calendar.isPending ? (
        <div className="space-y-section">
          <StatsSkeleton />
          <RowsSkeleton rows={3} />
        </div>
      ) : null}
      {calendar.isError ? <ErrorState error={calendar.error} onRetry={() => calendar.refetch()} /> : null}

      {calendar.data ? (
        <>
          {ready ? (
            <MustDoCard items={mustDos({ today, entries, unpaid, tasks: tasks.data ?? null, canBook })} />
          ) : null}
          <TodayGlance todays={todays} next={later[0]} />

          <StatGroup>
            <Stat
              featured
              icon={CalendarDays}
              label="Functions this week"
              value={thisWeek.length}
              hint={
                weddingsThisWeek === 0
                  ? "Next 7 days"
                  : weddingsThisWeek === 1
                    ? "Across 1 wedding"
                    : `Across ${weddingsThisWeek} weddings`
              }
            />
            {billingOpen ? (
              <Stat
                icon={IndianRupee}
                accent="gold"
                label="To collect"
                value={summary.data ? formatPaise(summary.data.outstanding_paise) : "—"}
                tone={summary.data && summary.data.outstanding_paise > 0 ? "warning" : "default"}
                hint={
                  invoices.data
                    ? overdueInvoices
                      ? `${overdueInvoices} overdue ${overdueInvoices === 1 ? "invoice" : "invoices"}`
                      : "Nothing overdue"
                    : "Issued invoices, unpaid"
                }
              />
            ) : null}
            {canClients ? (
              <Stat
                icon={ListChecks}
                accent="info"
                label="Open tasks"
                value={tasks.data ? openTasks.length : "—"}
                tone={overdueTasks > 0 ? "danger" : "default"}
                hint={tasks.data ? (overdueTasks ? `${overdueTasks} overdue` : "None overdue") : undefined}
              />
            ) : null}
            {canBook ? (
              <Stat
                icon={UserRoundX}
                label="Without crew"
                value={entries.filter(hasNobody).length}
                hint="Functions in the next 45 days"
              />
            ) : null}
          </StatGroup>

          {canFinance || canClients ? (
            <div className="gap-section grid lg:grid-cols-2">
              {canFinance ? (
                <UnpaidInvoices
                  lock={lock}
                  invoices={invoices}
                  unpaid={unpaid}
                  today={today}
                  showClients={canClients}
                />
              ) : null}
              {canClients ? <RecentActivity list={notifications} /> : null}
            </div>
          ) : null}
          <div className="hidden sm:block">
            <DashboardTrends showMoney={billingOpen} />
          </div>
        </>
      ) : null}
    </PageContainer>
  );
}
