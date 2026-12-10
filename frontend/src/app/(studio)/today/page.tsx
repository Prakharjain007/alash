"use client";

import Link from "next/link";

import { PageContainer } from "@/components/layout/page";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import { useTasks } from "@/features/crm/api";
import { daysBetween, hasNobody, openTasksByUrgency } from "@/features/dashboard/derive";
import { NeedsAttention, TodaySection } from "@/features/dashboard/sections";
import { DateAgenda, TodayMasthead } from "@/features/dashboard/today-agenda";
import { useNextSteps, useStalledSelections } from "@/features/gallery/api";
import { DueThisWeek } from "@/features/reports/due-this-week";
import { useCalendar } from "@/features/studio-data";
import { toIsoDate } from "@/lib/format";

const WINDOW_DAYS = 45;

/**
 * Today: the working view. What is being shot today, what is coming up in the next 45 days, and
 * what needs someone to act (open tasks, functions without crew, money due this week). No charts: those
 * live on the Dashboard.
 */
export default function TodayPage() {
  const can = useCan();
  const now = new Date();
  const today = toIsoDate(now);
  const end = toIsoDate(new Date(now.getFullYear(), now.getMonth(), now.getDate() + WINDOW_DAYS));
  const canBook = can("bookings.write");
  const canClients = can("clients.read");

  const calendar = useCalendar(today, end);
  const tasks = useTasks({}, canClients);
  const canGalleries = can("media.manage");
  const stalled = useStalledSelections(canGalleries);
  const canAllBookings = can("bookings.read_all");
  const nextSteps = useNextSteps(canAllBookings);
  const canMoney = can("billing.manage");

  const entries = calendar.data ?? [];
  const todays = entries.filter((e) => e.event_date === today);
  const later = entries.filter((e) => e.event_date > today);
  const uncovered = canBook
    ? later.filter((e) => hasNobody(e) && daysBetween(today, e.event_date) <= 14)
    : null;

  return (
    <PageContainer>
      <TodayMasthead
        today={today}
        todays={todays}
        next={later[0]}
        action={
          canBook ? (
            <Link
              href="/bookings/new"
              className={buttonVariants({ className: "bg-paper text-oxblood hover:bg-paper/90" })}
            >
              New booking
            </Link>
          ) : null
        }
      />

      {calendar.isPending ? <RowsSkeleton rows={3} /> : null}
      {calendar.isError ? <ErrorState error={calendar.error} onRetry={() => calendar.refetch()} /> : null}

      {calendar.data ? (
        <>
          {todays.length > 0 ? <TodaySection today={today} entries={todays} next={later[0]} /> : null}
          <div className="gap-section grid lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <DateAgenda
              today={today}
              entries={later}
              showCrewGaps={canBook}
              isEmpty={entries.length === 0}
              canBook={canBook}
            />
            {canClients || canBook || canGalleries || canMoney ? (
              <div className="min-w-0 space-y-4">
                <DueThisWeek enabled={canMoney} />
                <NeedsAttention
                  tasks={tasks.data ? openTasksByUrgency(tasks.data) : undefined}
                  tasksError={tasks.error}
                  onRetryTasks={() => tasks.refetch()}
                  showTasks={canClients}
                  uncovered={uncovered}
                  stalled={canGalleries ? (stalled.data ?? null) : null}
                  nextSteps={canAllBookings ? (nextSteps.data ?? null) : null}
                />
              </div>
            ) : null}
          </div>
        </>
      ) : null}
    </PageContainer>
  );
}
