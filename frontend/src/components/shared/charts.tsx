"use client";

import { useId, useState } from "react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ComposedChart, Line, XAxis, YAxis } from "recharts";

import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart";
import { formatPaise } from "@/lib/format";
import { currentRegion } from "@/lib/region";
import { cn } from "@/lib/utils";

/**
 * Studio Slate charts (Recharts, MIT). Colours come from tokens only: an oxblood-to-rani gradient for the
 * main series, gold for the comparison, burgundy for a line. Axes and grid stay quiet (ink-muted, line).
 * Interactive (2026-12-13): the hovered bar brightens, the tooltip gives exact figures, and the legend
 * chips show or hide a series. Always paired with a text summary or table elsewhere on the page, so the
 * chart is never the only way to read the data.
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

const AXIS = { stroke: "var(--c-ink-muted)", fontSize: 12, tickLine: false, axisLine: false } as const;

/** Gradients for bar and area fills, scoped by a per-chart id so two charts on a page don't clash. */
function Gradients({ id }: { id: string }) {
  return (
    <defs>
      <linearGradient id={`${id}-brand`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" style={{ stopColor: "var(--c-rani-deep)" }} />
        <stop offset="100%" style={{ stopColor: "var(--c-oxblood)" }} />
      </linearGradient>
      <linearGradient id={`${id}-gold`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" style={{ stopColor: "var(--c-champagne-light)" }} />
        <stop offset="100%" style={{ stopColor: "var(--c-champagne)" }} />
      </linearGradient>
      <linearGradient id={`${id}-area`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" style={{ stopColor: "var(--c-rani)", stopOpacity: 0.35 }} />
        <stop offset="100%" style={{ stopColor: "var(--c-rani)", stopOpacity: 0 }} />
      </linearGradient>
    </defs>
  );
}

/** Legend chips that show or hide a series. Pressed = shown. */
function SeriesToggle({
  config,
  hidden,
  onToggle,
}: {
  config: ChartConfig;
  hidden: Set<string>;
  onToggle: (key: string) => void;
}) {
  return (
    <div role="group" aria-label="Show or hide" className="flex flex-wrap justify-center gap-1.5 pt-3">
      {Object.entries(config).map(([key, item]) => {
        const shown = !hidden.has(key);
        return (
          <button
            key={key}
            type="button"
            aria-pressed={shown}
            onClick={() => onToggle(key)}
            className={cn(
              "border-line text-caption inline-flex min-h-8 items-center gap-1.5 rounded-full border px-3 font-medium transition-colors",
              shown ? "bg-surface text-ink" : "bg-surface-sunken text-ink-muted line-through",
              "hover:border-line-strong",
            )}
          >
            <span aria-hidden className="size-2.5 rounded-full" style={{ background: item.color }} />
            {item.label}
          </button>
        );
      })}
    </div>
  );
}

function useHidden() {
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const toggle = (key: string) =>
    setHidden((now) => {
      const next = new Set(now);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  return { hidden, toggle };
}

const ACTIVE_BAR = { fillOpacity: 0.85, stroke: "var(--c-rani)", strokeWidth: 1 };

export type MoneyMonth = {
  month: string;
  invoiced_paise: number;
  received_paise: number;
  expenses_paise: number;
};

const moneyConfig = {
  received_paise: { label: "Received", color: "var(--c-oxblood)" },
  invoiced_paise: { label: "Invoiced", color: "var(--c-champagne)" },
  expenses_paise: { label: "Spent", color: "var(--c-burgundy)" },
} satisfies ChartConfig;

export function MoneyByMonthChart({ data, className }: { data: MoneyMonth[]; className?: string }) {
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  const { hidden, toggle } = useHidden();
  return (
    <div>
      <ChartContainer config={moneyConfig} className={className ?? "aspect-auto h-64 w-full"}>
        <ComposedChart data={data} margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
          <Gradients id={id} />
          <CartesianGrid vertical={false} stroke="var(--c-line)" strokeDasharray="3 4" />
          <XAxis dataKey="month" tickFormatter={monthLabel} {...AXIS} tickMargin={8} />
          <YAxis tickFormatter={shortRupees} width={52} {...AXIS} />
          <ChartTooltip
            cursor={{ fill: "var(--c-champagne-subtle)" }}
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
          <Bar
            dataKey="received_paise"
            hide={hidden.has("received_paise")}
            fill={`url(#${id}-brand)`}
            activeBar={ACTIVE_BAR}
            radius={[6, 6, 0, 0]}
            maxBarSize={28}
          />
          <Bar
            dataKey="invoiced_paise"
            hide={hidden.has("invoiced_paise")}
            fill={`url(#${id}-gold)`}
            activeBar={ACTIVE_BAR}
            radius={[6, 6, 0, 0]}
            maxBarSize={28}
          />
          <Line
            dataKey="expenses_paise"
            hide={hidden.has("expenses_paise")}
            type="monotone"
            stroke="var(--color-expenses_paise)"
            strokeWidth={2}
            dot={{ r: 3 }}
            activeDot={{ r: 5, stroke: "var(--c-surface)", strokeWidth: 2 }}
          />
        </ComposedChart>
      </ChartContainer>
      <SeriesToggle config={moneyConfig} hidden={hidden} onToggle={toggle} />
    </div>
  );
}

export type SeasonMonth = { month: string; functions: number; weddings: number };

const seasonConfig = {
  functions: { label: "Functions", color: "var(--c-oxblood)" },
  weddings: { label: "Weddings", color: "var(--c-champagne)" },
} satisfies ChartConfig;

export function SeasonChart({ data, className }: { data: SeasonMonth[]; className?: string }) {
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  const { hidden, toggle } = useHidden();
  return (
    <div>
      <ChartContainer config={seasonConfig} className={className ?? "aspect-auto h-64 w-full"}>
        <BarChart data={data} margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
          <Gradients id={id} />
          <CartesianGrid vertical={false} stroke="var(--c-line)" strokeDasharray="3 4" />
          <XAxis dataKey="month" tickFormatter={monthLabel} {...AXIS} tickMargin={8} />
          <YAxis allowDecimals={false} width={28} {...AXIS} />
          <ChartTooltip
            cursor={{ fill: "var(--c-champagne-subtle)" }}
            content={
              <ChartTooltipContent
                labelFormatter={(_, p) => (p?.[0] ? monthLabel(String(p[0].payload.month)) : "")}
              />
            }
          />
          <Bar
            dataKey="functions"
            hide={hidden.has("functions")}
            fill={`url(#${id}-brand)`}
            activeBar={ACTIVE_BAR}
            radius={[6, 6, 0, 0]}
            maxBarSize={28}
          />
          <Bar
            dataKey="weddings"
            hide={hidden.has("weddings")}
            fill={`url(#${id}-gold)`}
            activeBar={ACTIVE_BAR}
            radius={[6, 6, 0, 0]}
            maxBarSize={28}
          />
        </BarChart>
      </ChartContainer>
      <SeriesToggle config={seasonConfig} hidden={hidden} onToggle={toggle} />
    </div>
  );
}

export type TrendPoint = { month: string; value: number };

/** One series over months as a soft rani area: revenue, sign-ups. `money` formats paise. */
export function TrendChart({
  data,
  label,
  money = false,
  className,
}: {
  data: TrendPoint[];
  label: string;
  money?: boolean;
  className?: string;
}) {
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  const config = { value: { label, color: "var(--c-rani)" } } satisfies ChartConfig;
  return (
    <ChartContainer config={config} className={className ?? "aspect-auto h-56 w-full"}>
      <AreaChart data={data} margin={{ top: 8, right: 8, left: 4, bottom: 0 }}>
        <Gradients id={id} />
        <CartesianGrid vertical={false} stroke="var(--c-line)" strokeDasharray="3 4" />
        <XAxis dataKey="month" tickFormatter={monthLabel} {...AXIS} tickMargin={8} />
        <YAxis
          allowDecimals={false}
          tickFormatter={money ? shortRupees : undefined}
          width={money ? 52 : 28}
          {...AXIS}
        />
        <ChartTooltip
          cursor={{ stroke: "var(--c-rani)", strokeDasharray: "3 3" }}
          content={
            <ChartTooltipContent
              labelFormatter={(_, p) => (p?.[0] ? monthLabel(String(p[0].payload.month)) : "")}
              formatter={(value) => (
                <div className="flex w-full justify-between gap-4">
                  <span className="text-ink-soft">{label}</span>
                  <span className="text-ink font-medium tabular-nums">
                    {money ? formatPaise(Number(value)) : Number(value)}
                  </span>
                </div>
              )}
            />
          }
        />
        <Area
          dataKey="value"
          type="monotone"
          stroke="var(--c-rani)"
          strokeWidth={2.5}
          fill={`url(#${id}-area)`}
          dot={false}
          activeDot={{ r: 5, fill: "var(--c-rani)", stroke: "var(--c-surface)", strokeWidth: 2 }}
        />
      </AreaChart>
    </ChartContainer>
  );
}
