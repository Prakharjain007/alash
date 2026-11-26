"use client";

import { Bar, BarChart, CartesianGrid, ComposedChart, Line, XAxis, YAxis } from "recharts";

import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import { formatPaise } from "@/lib/format";
import { currentRegion } from "@/lib/region";

/**
 * Studio Slate charts. Colours come from tokens only: oxblood for the main series, champagne for the
 * comparison, burgundy for a line. Axes and grid stay quiet (ink-muted, line). Always paired with a
 * text summary or table elsewhere on the page, so the chart is never the only way to read the data.
 */

const MONTH = new Intl.DateTimeFormat("en-GB", { month: "short" }); // "Nov" in any region
function monthLabel(ym: string): string {
  const [y, m] = ym.split("-").map(Number);
  return MONTH.format(new Date(y, m - 1, 1));
}

/** "₹2.5L" / "₹40K" (India) or "$2.5K" / "$1.2M" (US) for axis ticks; the tooltip shows the exact amount. */
function shortRupees(paise: number): string {
  const { symbol, country } = currentRegion();
  const r = paise / 100;
  const one = (n: number) => n.toFixed(1).replace(/\.0$/, "");
  if (country === "IN") {
    if (r >= 1e7) return `${symbol}${one(r / 1e7)}Cr`;
    if (r >= 1e5) return `${symbol}${one(r / 1e5)}L`;
  } else {
    if (r >= 1e6) return `${symbol}${one(r / 1e6)}M`;
  }
  if (r >= 1e3) return `${symbol}${Math.round(r / 1e3)}K`;
  return `${symbol}${Math.round(r)}`;
}

const AXIS = { stroke: "var(--color-ink-muted)", fontSize: 12, tickLine: false, axisLine: false } as const;

export type MoneyMonth = {
  month: string;
  invoiced_paise: number;
  received_paise: number;
  expenses_paise: number;
};

const moneyConfig = {
  received_paise: { label: "Received", color: "var(--color-oxblood)" },
  invoiced_paise: { label: "Invoiced", color: "var(--color-champagne)" },
  expenses_paise: { label: "Spent", color: "var(--color-burgundy)" },
} satisfies ChartConfig;

export function MoneyByMonthChart({ data, className }: { data: MoneyMonth[]; className?: string }) {
  return (
    <ChartContainer config={moneyConfig} className={className ?? "aspect-auto h-64 w-full"}>
      <ComposedChart data={data} margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke="var(--color-line)" />
        <XAxis dataKey="month" tickFormatter={monthLabel} {...AXIS} tickMargin={8} />
        <YAxis tickFormatter={shortRupees} width={52} {...AXIS} />
        <ChartTooltip
          cursor={{ fill: "var(--color-surface-sunken)" }}
          content={
            <ChartTooltipContent
              labelFormatter={(_, p) => (p?.[0] ? monthLabel(String(p[0].payload.month)) : "")}
              formatter={(value, name) => (
                <div className="flex w-full justify-between gap-4">
                  <span className="text-ink-soft">
                    {moneyConfig[name as keyof typeof moneyConfig]?.label}
                  </span>
                  <span className="text-ink font-medium tabular-nums">{formatPaise(Number(value))}</span>
                </div>
              )}
            />
          }
        />
        <ChartLegend content={<ChartLegendContent />} />
        <Bar
          dataKey="received_paise"
          fill="var(--color-received_paise)"
          radius={[4, 4, 0, 0]}
          maxBarSize={28}
        />
        <Bar
          dataKey="invoiced_paise"
          fill="var(--color-invoiced_paise)"
          radius={[4, 4, 0, 0]}
          maxBarSize={28}
        />
        <Line
          dataKey="expenses_paise"
          type="monotone"
          stroke="var(--color-expenses_paise)"
          strokeWidth={2}
          dot={{ r: 3 }}
        />
      </ComposedChart>
    </ChartContainer>
  );
}

export type SeasonMonth = { month: string; functions: number; weddings: number };

const seasonConfig = {
  functions: { label: "Functions", color: "var(--color-oxblood)" },
  weddings: { label: "Weddings", color: "var(--color-champagne)" },
} satisfies ChartConfig;

export function SeasonChart({ data, className }: { data: SeasonMonth[]; className?: string }) {
  return (
    <ChartContainer config={seasonConfig} className={className ?? "aspect-auto h-64 w-full"}>
      <BarChart data={data} margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke="var(--color-line)" />
        <XAxis dataKey="month" tickFormatter={monthLabel} {...AXIS} tickMargin={8} />
        <YAxis allowDecimals={false} width={28} {...AXIS} />
        <ChartTooltip
          cursor={{ fill: "var(--color-surface-sunken)" }}
          content={
            <ChartTooltipContent
              labelFormatter={(_, p) => (p?.[0] ? monthLabel(String(p[0].payload.month)) : "")}
            />
          }
        />
        <ChartLegend content={<ChartLegendContent />} />
        <Bar dataKey="functions" fill="var(--color-functions)" radius={[4, 4, 0, 0]} maxBarSize={28} />
        <Bar dataKey="weddings" fill="var(--color-weddings)" radius={[4, 4, 0, 0]} maxBarSize={28} />
      </BarChart>
    </ChartContainer>
  );
}
