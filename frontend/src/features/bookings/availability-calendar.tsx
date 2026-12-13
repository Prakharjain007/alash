"use client";

import { Calendar, ConfigProvider } from "antd";
import dayjs, { type Dayjs } from "dayjs";
import { useMemo, useState } from "react";

import { dayState, useAvailabilityDays, type DayState } from "@/features/bookings/availability-api";
import { useCalendar, type S } from "@/features/studio-data";
import { cn } from "@/lib/utils";

import { useBookingControlTheme } from "./antd-theme";

const STATE: Record<DayState, { legend: string; cell: string; dot: string }> = {
  free: { legend: "Free", cell: "bg-success-subtle text-success", dot: "bg-success" },
  hold: { legend: "Hold (query or tentative)", cell: "bg-warning-subtle text-warning", dot: "bg-warning" },
  booked: { legend: "Booked", cell: "bg-rani-subtle text-rani-deep", dot: "bg-burgundy" },
  limited: { legend: "Room left", cell: "bg-info-subtle text-info", dot: "bg-info" },
  full: { legend: "Full", cell: "bg-danger-subtle text-danger", dot: "bg-danger" },
  closed: { legend: "Closed", cell: "bg-surface-sunken text-ink-soft", dot: "bg-ink-muted" },
};

function stateLabel(state: DayState, day: S["DayCount"] | undefined): string {
  if (state === "limited" && day?.limit != null) return `${day.limit - day.booked} left`;
  return {
    free: "Free",
    hold: "Hold",
    booked: "Booked",
    limited: "Room left",
    full: "Full",
    closed: "Closed",
  }[state];
}

/**
 * Month calendar for picking a function date that shows how busy each day already is.
 * Busy days stay selectable: clashes warn, they never block (CLAUDE.md, booking rules).
 */
export function AvailabilityCalendar({
  selected,
  onSelect,
}: {
  selected: Date | undefined;
  onSelect: (date: Date) => void;
}) {
  const controlTheme = useBookingControlTheme();
  const [month, setMonth] = useState<Dayjs>(() => dayjs(selected ?? new Date()).startOf("month"));
  // The grid shows parts of the previous and next month too.
  const start = month.subtract(7, "day").format("YYYY-MM-DD");
  const end = month.endOf("month").add(14, "day").format("YYYY-MM-DD");
  const calendar = useCalendar(start, end);
  const availability = useAvailabilityDays(start, end);
  const counts = useMemo(
    () => new Map((availability.data?.days ?? []).map((d) => [d.day, d])),
    [availability.data],
  );

  const byDay = useMemo(() => {
    const map = new Map<string, S["CalendarEntry"][]>();
    for (const entry of calendar.data ?? []) {
      const list = map.get(entry.event_date) ?? [];
      list.push(entry);
      map.set(entry.event_date, list);
    }
    return map;
  }, [calendar.data]);

  const selectedKey = selected ? dayjs(selected).format("YYYY-MM-DD") : null;
  const selectedEntries = selectedKey ? (byDay.get(selectedKey) ?? []) : [];
  const selectedCount = selectedKey ? counts.get(selectedKey) : undefined;
  const selectedState = dayState(selectedCount);

  return (
    <div className="w-[min(22rem,calc(100vw-2rem))] p-1">
      <ConfigProvider
        theme={controlTheme}
        getPopupContainer={(trigger) => trigger?.parentElement ?? document.body}
      >
        <Calendar
          fullscreen={false}
          defaultValue={selected ? dayjs(selected) : undefined}
          onPanelChange={(date) => setMonth(date.startOf("month"))}
          onSelect={(date, { source }) => {
            if (source === "date") onSelect(date.toDate());
          }}
          fullCellRender={(date, info) => {
            if (info.type !== "date") return info.originNode;
            const key = date.format("YYYY-MM-DD");
            const inMonth = date.isSame(month, "month");
            const entries = byDay.get(key);
            const count = counts.get(key);
            const state = dayState(count);
            const label = stateLabel(state, count);
            const isSelected = key === selectedKey;
            const isToday = date.isSame(dayjs(), "day");
            const past = date.isBefore(dayjs(), "day");
            const names = entries?.map((e) => `${e.order_title}, ${e.function_name}`).join("; ");
            return (
              <button
                type="button"
                aria-label={`${date.format("D MMMM YYYY")}, ${label}${names ? `: ${names}` : ""}`}
                aria-pressed={isSelected}
                aria-current={isToday ? "date" : undefined}
                title={names}
                className={cn(
                  "flex h-11 w-full flex-col items-center justify-center rounded-md leading-tight transition-colors",
                  !inMonth && "text-ink-muted opacity-40",
                  inMonth && !isSelected && STATE[state].cell,
                  inMonth && !isSelected && past && "opacity-60",
                  isSelected && "bg-oxblood text-paper",
                  isToday && !isSelected && "ring-burgundy ring-2 ring-inset",
                  !isSelected && "hover:brightness-95",
                )}
              >
                <span
                  className={cn("text-sm font-semibold tabular-nums", isSelected ? "text-paper" : "text-ink")}
                >
                  {date.date()}
                </span>
                {inMonth ? <span className="text-caption font-medium">{label}</span> : null}
              </button>
            );
          }}
        />
      </ConfigProvider>
      <ul
        aria-label="Calendar key"
        className="text-ink-soft text-caption mt-2 flex flex-wrap gap-x-4 gap-y-1 px-2"
      >
        {(Object.keys(STATE) as DayState[]).map((state) => (
          <li key={state} className="flex items-center gap-1.5">
            <span aria-hidden className={cn("size-2 rounded-full", STATE[state].dot)} />
            {STATE[state].legend}
          </li>
        ))}
      </ul>
      {selectedState === "closed" || selectedState === "full" ? (
        <p className="bg-danger-subtle text-danger mt-2 rounded-lg px-3 py-2 text-sm" role="status">
          {selectedState === "closed"
            ? "You closed this date"
            : `This date is full (${selectedCount?.booked} of ${selectedCount?.limit} booked)`}
          {selectedCount?.note ? `: ${selectedCount.note}` : ""}. You can still pick it.
        </p>
      ) : null}
      {selectedEntries.length ? (
        <div className="border-line mt-2 border-t px-2 pt-2 text-sm" role="status">
          <p className="text-ink font-medium">Already on {dayjs(selected).format("D MMM")}:</p>
          <ul className="text-ink-soft mt-1 space-y-0.5">
            {selectedEntries.slice(0, 3).map((e) => (
              <li key={e.function_id}>
                {e.order_title} · {e.function_name}
                {e.tentative ? " (hold)" : ""}
              </li>
            ))}
            {selectedEntries.length > 3 ? <li>and {selectedEntries.length - 3} more</li> : null}
          </ul>
          <p className="text-ink-muted text-caption mt-1">
            You can still pick this date; clashes are only a warning.
          </p>
        </div>
      ) : null}
    </div>
  );
}
