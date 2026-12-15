"use client";

import { CalendarCheck2, CalendarX2, ListChecks } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { DatePicker } from "@/components/shared/date-picker";
import { Field, FormActions } from "@/components/shared/form-layout";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { useCan } from "@/features/auth/me-context";
import {
  useAvailabilitySettings,
  useRemoveDayLimit,
  useSetDayLimit,
  useSetFunctionsPerDay,
} from "@/features/bookings/availability-api";
import { useCalendar } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

const PER_DAY = Array.from({ length: 10 }, (_, i) => i + 1);

function plural(n: number, word: string) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

function errorText(e: unknown, fallback: string) {
  return e instanceof ApiError ? e.message : fallback;
}

/** Settings, Availability: how many functions make a day full, and dates closed or limited. */
export default function AvailabilitySettingsPage() {
  const settings = useAvailabilitySettings();
  return (
    <>
      <PageHeader
        back={{ href: "/settings", label: "Settings" }}
        title="Booking capacity"
        description="Tell the booking calendar how much work you take. Full and closed days show when you pick a date, and only warn: you can still book them."
      />
      {settings.isPending ? <RowsSkeleton rows={3} /> : null}
      {settings.isError ? <ErrorState error={settings.error} onRetry={() => settings.refetch()} /> : null}
      {settings.data ? (
        <>
          <PerDaySection
            key={String(settings.data.functions_per_day)}
            current={settings.data.functions_per_day}
          />
          <CloseDateSection />
          <LimitsSection limits={settings.data.limits} />
        </>
      ) : null}
    </>
  );
}

function PerDaySection({ current }: { current: number | null }) {
  const can = useCan();
  const save = useSetFunctionsPerDay();
  const [value, setValue] = useState(current === null ? "" : String(current));
  const dirty = value !== (current === null ? "" : String(current));

  async function submit() {
    try {
      await save.mutateAsync(value ? Number(value) : null);
      toast.success(value ? `A day is full at ${plural(Number(value), "function")}.` : "No daily limit.");
    } catch (e) {
      toast.error(errorText(e, "Couldn't save the daily limit."));
    }
  }

  return (
    <Section
      look="band"
      icon={CalendarCheck2}
      title="Functions per day"
      description="How many functions your studio can cover in one day. Only booked functions on a fixed date count; queries and pencilled-in dates are holds."
    >
      <Panel>
        <form
          className="flex flex-wrap items-end gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <Field
            label="A day is full at"
            htmlFor="functions-per-day"
            hint="Each date can have its own limit below."
            className="w-full sm:w-64"
          >
            <NativeSelect
              id="functions-per-day"
              value={value}
              disabled={!can("studio.manage")}
              onChange={(e) => setValue(e.target.value)}
            >
              <option value="">No limit</option>
              {PER_DAY.map((n) => (
                <option key={n} value={n}>
                  {plural(n, "function")}
                </option>
              ))}
            </NativeSelect>
          </Field>
          {can("studio.manage") ? (
            <Button type="submit" variant="outline" disabled={!dirty || save.isPending} className="mb-5">
              Save limit
            </Button>
          ) : null}
        </form>
      </Panel>
    </Section>
  );
}

type Mode = "close" | "fewer";

function CloseDateSection() {
  const can = useCan();
  const setLimit = useSetDayLimit();
  const [day, setDay] = useState("");
  const [mode, setMode] = useState<Mode>("close");
  const [count, setCount] = useState("1");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string>();
  const valid = /^\d{4}-\d{2}-\d{2}$/.test(day);
  const onDay = useCalendar(valid ? day : "2000-01-01", valid ? day : "2000-01-01");
  const booked = valid ? (onDay.data ?? []) : [];
  if (!can("bookings.write")) return null;

  async function submit() {
    if (!valid) return setError("Choose a date.");
    setError(undefined);
    try {
      await setLimit.mutateAsync({
        day,
        max_functions: mode === "close" ? 0 : Number(count),
        note: note.trim() || null,
      });
      toast.success(
        mode === "close"
          ? `${formatDate(day)} is closed.`
          : `${formatDate(day)} takes up to ${plural(Number(count), "function")}.`,
      );
      setDay("");
      setNote("");
    } catch (e) {
      setError(errorText(e, "Couldn't save this date."));
    }
  }

  const today = new Date();
  today.setHours(0, 0, 0, 0);

  return (
    <Section
      look="ruled"
      icon={CalendarX2}
      title="Close a date or take fewer bookings"
      description="For a holiday, a family function, or a day you already have enough work."
    >
      <Panel>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Date" htmlFor="limit-day" required error={error}>
              <DatePicker
                id="limit-day"
                value={day}
                onChange={setDay}
                fromDate={today}
                invalid={Boolean(error)}
              />
            </Field>
            <Field label="Note" htmlFor="limit-note" hint="Only your team sees it.">
              <Input
                id="limit-note"
                value={note}
                maxLength={200}
                placeholder="e.g. Family wedding"
                onChange={(e) => setNote(e.target.value)}
              />
            </Field>
          </div>

          <fieldset className="space-y-2">
            <legend className="text-ink text-sm font-medium">On this date</legend>
            <div className="grid gap-2 sm:grid-cols-2">
              {(
                [
                  ["close", "Close the date", "No bookings that day."],
                  ["fewer", "Take fewer bookings", "Set how many functions that day takes."],
                ] as const
              ).map(([value, title, body]) => (
                <label
                  key={value}
                  className={cn(
                    "border-line-strong flex cursor-pointer gap-3 rounded-lg border p-3 transition-colors",
                    mode === value ? "border-oxblood bg-champagne-subtle" : "hover:bg-surface-sunken",
                  )}
                >
                  <input
                    type="radio"
                    name="limit-mode"
                    value={value}
                    checked={mode === value}
                    onChange={() => setMode(value)}
                    className="accent-oxblood mt-1"
                  />
                  <span>
                    <span className="text-ink block text-sm font-medium">{title}</span>
                    <span className="text-ink-soft text-caption">{body}</span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>

          {mode === "fewer" ? (
            <Field label="Functions that day" htmlFor="limit-count" className="sm:w-64">
              <NativeSelect id="limit-count" value={count} onChange={(e) => setCount(e.target.value)}>
                {PER_DAY.map((n) => (
                  <option key={n} value={n}>
                    {plural(n, "function")}
                  </option>
                ))}
              </NativeSelect>
            </Field>
          ) : null}

          {booked.length ? (
            <div className="bg-warning-subtle text-warning rounded-lg px-4 py-3 text-sm" role="status">
              <p className="font-medium">Already on {formatDate(day)}:</p>
              <ul className="mt-1 space-y-0.5">
                {booked.map((e) => (
                  <li key={e.function_id}>
                    {e.order_title} · {e.function_name}
                    {e.tentative ? " (hold)" : ""}
                  </li>
                ))}
              </ul>
              <p className="mt-1">These bookings stay as they are.</p>
            </div>
          ) : null}

          <FormActions>
            <Button type="submit" state={setLimit.status} disabled={setLimit.isPending}>
              {mode === "close" ? "Close date" : "Save date limit"}
            </Button>
          </FormActions>
        </form>
      </Panel>
    </Section>
  );
}

function LimitsSection({
  limits,
}: {
  limits: { day: string; max_functions: number; note: string | null; booked: number }[];
}) {
  const can = useCan();
  const remove = useRemoveDayLimit();

  async function removeOne(day: string) {
    try {
      await remove.mutateAsync(day);
      toast.success(`${formatDate(day)} is open again.`);
    } catch (e) {
      toast.error(errorText(e, "Couldn't remove this date."));
    }
  }

  return (
    <Section
      look="ruled"
      icon={ListChecks}
      title="Closed dates and limits"
      description="From today on, nearest first."
    >
      {limits.length === 0 ? (
        <EmptyState
          title="No closed dates"
          body="Dates you close or limit show here, with what's already booked on them."
        />
      ) : (
        <Panel flush>
          <ul aria-label="Closed dates and limits" className="divide-line divide-y">
            {limits.map((l) => (
              <li key={l.day} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 sm:px-6">
                <div className="min-w-0 space-y-1">
                  <p className="text-ink flex flex-wrap items-center gap-2">
                    <span className="font-medium tabular-nums">{formatDate(l.day)}</span>
                    {l.max_functions === 0 ? (
                      <Badge variant="danger">Closed</Badge>
                    ) : (
                      <Badge variant="warning">Up to {plural(l.max_functions, "function")}</Badge>
                    )}
                  </p>
                  <p className="text-ink-soft text-sm">
                    {[l.note, l.booked ? `${plural(l.booked, "function")} already booked` : "Nothing booked"]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                </div>
                {can("bookings.write") ? (
                  <Button
                    variant="outline"
                    size="sm"
                    aria-label={`Open ${formatDate(l.day)} again`}
                    state={remove.status}
                    disabled={remove.isPending}
                    onClick={() => void removeOne(l.day)}
                  >
                    Remove
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </Section>
  );
}
