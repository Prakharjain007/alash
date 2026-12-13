"use client";

import { CalendarRange, IndianRupee } from "lucide-react";
import { addMonths, endOfMonth, format, startOfMonth } from "date-fns";
import dynamic from "next/dynamic";
import Link from "next/link";

import { Panel, Section } from "@/components/layout/page";
import type { SeasonMonth } from "@/components/shared/charts";
import { ErrorState } from "@/components/shared/states";
import { buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useTrends } from "@/features/billing/api";
import { useCalendar } from "@/features/studio-data";
import { formatPaise } from "@/lib/format";

// recharts is only loaded when a chart is on screen.
const loading = () => <Skeleton className="h-64 w-full rounded-xl" />;
const MoneyByMonthChart = dynamic(
  () => import("@/components/shared/charts").then((m) => m.MoneyByMonthChart),
  {
    ssr: false,
    loading,
  },
);
const SeasonChart = dynamic(() => import("@/components/shared/charts").then((m) => m.SeasonChart), {
  ssr: false,
  loading,
});

const MONTHS_AHEAD = 6;

/**
 * Functions and weddings per month for the next six months. The calendar API serves at most 92 days
 * per request, so this asks for two three-month windows and merges them.
 */
function useSeason(now: Date): { data: SeasonMonth[] | undefined; error: unknown; refetch: () => void } {
  const window = (from: number) => ({
    start: format(startOfMonth(addMonths(now, from)), "yyyy-MM-dd"),
    end: format(endOfMonth(addMonths(now, from + 2)), "yyyy-MM-dd"),
  });
  const first = window(0);
  const second = window(3);
  const a = useCalendar(first.start, first.end);
  const b = useCalendar(second.start, second.end);
  const entries = a.data && b.data ? [...a.data, ...b.data] : undefined;
  const data = entries
    ? Array.from({ length: MONTHS_AHEAD }, (_, i) => {
        const month = format(addMonths(now, i), "yyyy-MM");
        const inMonth = entries.filter((e) => e.event_date.startsWith(month));
        return { month, functions: inMonth.length, weddings: new Set(inMonth.map((e) => e.order_id)).size };
      })
    : undefined;
  return {
    data,
    error: a.error ?? b.error,
    refetch: () => {
      void a.refetch();
      void b.refetch();
    },
  };
}

/** The dashboard's two graphs: money over the last six months, and the season ahead. */
export function DashboardTrends({ showMoney }: { showMoney: boolean }) {
  const now = new Date();
  const money = useTrends(6, showMoney);
  const season = useSeason(now);
  const busiest = season.data?.reduce((a, b) => (b.functions > a.functions ? b : a));
  const received = money.data?.reduce((sum, m) => sum + m.received_paise, 0) ?? 0;
  // A new studio has nothing to plot yet; two empty grids only add noise, so hide them.
  const moneyEmpty =
    !showMoney ||
    money.data?.every((m) => !m.received_paise && !m.invoiced_paise && !m.expenses_paise) === true;
  const seasonEmpty = season.data?.every((m) => m.functions === 0) === true;
  if (moneyEmpty && seasonEmpty) return null;

  return (
    <div className={showMoney ? "grid gap-4 lg:grid-cols-2" : "grid gap-4"}>
      {showMoney ? (
        <Section
          look="band"
          icon={IndianRupee}
          eyebrow="Last 6 months"
          title="Money in and out"
          description={money.data ? `${formatPaise(received)} received in six months.` : undefined}
          actions={
            <Link href="/billing" className={buttonVariants({ variant: "ghost", size: "sm" })}>
              Billing
            </Link>
          }
        >
          <Panel>
            {money.isError ? <ErrorState error={money.error} onRetry={() => money.refetch()} /> : null}
            {money.data ? <MoneyByMonthChart data={money.data} /> : money.isPending ? loading() : null}
          </Panel>
        </Section>
      ) : null}
      <Section
        look="ruled"
        icon={CalendarRange}
        eyebrow="Next 6 months"
        title="The season ahead"
        description={
          busiest && busiest.functions > 0
            ? `Busiest month: ${format(new Date(`${busiest.month}-01`), "MMMM")}, with ${busiest.functions} functions.`
            : "No functions booked in the next six months yet."
        }
        actions={
          <Link href="/calendar" className={buttonVariants({ variant: "ghost", size: "sm" })}>
            Calendar
          </Link>
        }
      >
        <Panel>
          {season.error ? <ErrorState error={season.error} onRetry={season.refetch} /> : null}
          {season.data ? <SeasonChart data={season.data} /> : loading()}
        </Panel>
      </Section>
    </div>
  );
}
