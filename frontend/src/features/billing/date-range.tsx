"use client";

import { endOfMonth, format, startOfMonth, subMonths } from "date-fns";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { DatePicker } from "@/components/shared/date-picker";
import { NativeSelect } from "@/components/ui/native-select";
import { financialYear } from "@/features/billing/parts";
import { formatDate } from "@/lib/format";

/**
 * One date range for the whole billing area, kept in the URL (?period=… or ?from=…&to=…) so it
 * survives switching tabs and reloading. Defaults to this financial year.
 */
export type BillingRange = { start: string; end: string; label: string; key: string };

const PRESETS = [
  { value: "fy", label: "This financial year" },
  { value: "last-fy", label: "Last financial year" },
  { value: "month", label: "This month" },
  { value: "last-month", label: "Last month" },
  { value: "3m", label: "Last 3 months" },
  { value: "all", label: "All time" },
  { value: "custom", label: "Custom dates" },
] as const;
type Preset = (typeof PRESETS)[number]["value"];

const iso = (d: Date) => format(d, "yyyy-MM-dd");

function presetRange(preset: Preset, today: Date): { start: string; end: string } {
  const fy = financialYear(today);
  switch (preset) {
    case "last-fy": {
      const prev = financialYear(new Date(Number(fy.start.slice(0, 4)), 2, 1));
      return { start: prev.start, end: prev.end };
    }
    case "month":
      return { start: iso(startOfMonth(today)), end: iso(endOfMonth(today)) };
    case "last-month": {
      const m = subMonths(today, 1);
      return { start: iso(startOfMonth(m)), end: iso(endOfMonth(m)) };
    }
    case "3m":
      return { start: iso(startOfMonth(subMonths(today, 2))), end: iso(endOfMonth(today)) };
    case "all":
      return { start: "2000-01-01", end: iso(today) };
    default:
      return { start: fy.start, end: fy.end };
  }
}

function readPreset(raw: string | null): Preset {
  return PRESETS.some((p) => p.value === raw) ? (raw as Preset) : "fy";
}

export function useBillingRange(): BillingRange {
  const params = useSearchParams();
  const preset = readPreset(params.get("period"));
  const today = new Date();
  if (preset === "custom") {
    const start = params.get("from") || presetRange("fy", today).start;
    const end = params.get("to") || iso(today);
    return { start, end, label: `${formatDate(start)} to ${formatDate(end)}`, key: `${start}|${end}` };
  }
  const r = presetRange(preset, today);
  const name = PRESETS.find((p) => p.value === preset)!.label;
  const label =
    preset === "fy" || preset === "last-fy"
      ? `${financialYear(new Date(r.start)).label} (${formatDate(r.start)} to ${formatDate(r.end)})`
      : preset === "all"
        ? "All time"
        : `${name} (${formatDate(r.start)} to ${formatDate(r.end)})`;
  return { ...r, label, key: `${r.start}|${r.end}` };
}

/** Page offset that resets to the first page whenever the range changes. */
export function useRangePaging(range: BillingRange): [number, (offset: number) => void] {
  const [paging, setPaging] = useState({ key: range.key, offset: 0 });
  const offset = paging.key === range.key ? paging.offset : 0;
  return [offset, (o: number) => setPaging({ key: range.key, offset: o })];
}

export function BillingRangeFilter() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const preset = readPreset(params.get("period"));
  const range = useBillingRange();

  function update(next: Record<string, string | null>) {
    const q = new URLSearchParams(params.toString());
    for (const [k, v] of Object.entries(next)) {
      if (v) q.set(k, v);
      else q.delete(k);
    }
    const s = q.toString();
    router.replace(s ? `${pathname}?${s}` : pathname, { scroll: false });
  }

  return (
    <div className="bg-surface border-line shadow-card flex flex-wrap items-end gap-3 rounded-2xl border p-4">
      <div className="w-full space-y-1.5 sm:w-56">
        <label htmlFor="billing-period" className="text-ink block text-sm font-medium">
          Period
        </label>
        <NativeSelect
          id="billing-period"
          value={preset}
          onChange={(e) => {
            const v = e.target.value as Preset;
            if (v === "custom") update({ period: "custom", from: range.start, to: range.end });
            else update({ period: v === "fy" ? null : v, from: null, to: null });
          }}
        >
          {PRESETS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </NativeSelect>
      </div>
      {preset === "custom" ? (
        <div className="grid w-full grid-cols-2 gap-3 sm:w-auto sm:grid-cols-[11rem_11rem]">
          <div className="space-y-1.5">
            <label htmlFor="billing-from" className="text-ink block text-sm font-medium">
              From
            </label>
            <DatePicker id="billing-from" value={range.start} onChange={(v) => v && update({ from: v })} />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="billing-to" className="text-ink block text-sm font-medium">
              To
            </label>
            <DatePicker id="billing-to" value={range.end} onChange={(v) => v && update({ to: v })} />
          </div>
        </div>
      ) : null}
      <p className="text-ink-soft pb-2.5 text-sm" aria-live="polite">
        Showing {range.label}
      </p>
    </div>
  );
}
