"use client";

import { CalendarX2, CircleAlert, Pencil } from "lucide-react";
import type { ReactNode } from "react";

import { Panel } from "@/components/layout/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { METHOD_LABELS } from "@/features/billing/api";
import type { S } from "@/features/studio-data";
import { formatDate, formatPaise, formatTime, rupeesToPaise } from "@/lib/format";

import type { BookingValues } from "./booking-form";
import { ClashList } from "./parts";

/** Steps of the booking wizard the review links back to (same order as STEPS). */
const STEP = { booking: 0, functions: 1, payment: 2, contacts: 3 } as const;

function ReviewCard({
  title,
  step,
  onEdit,
  children,
}: {
  title: string;
  step: number;
  onEdit: (step: number) => void;
  children: ReactNode;
}) {
  return (
    <Panel className="space-y-3">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-ink text-subsection font-semibold">{title}</h3>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => onEdit(step)}
          aria-label={`Edit ${title.toLowerCase()}`}
        >
          <Pencil aria-hidden />
          Edit
        </Button>
      </div>
      {children}
    </Panel>
  );
}

function Item({ label, value, wide = false }: { label: string; value: ReactNode; wide?: boolean }) {
  const empty = value === null || value === undefined || value === "";
  return (
    <div className={wide ? "sm:col-span-2 lg:col-span-3" : undefined}>
      <dt className="text-ink-muted text-caption">{label}</dt>
      <dd className={empty ? "text-ink-muted" : "text-ink wrap-break-word"}>{empty ? "—" : value}</dd>
    </div>
  );
}

/** Dates the studio closed, or that are already full for its functions-per-day limit. Warns only. */
export function DayWarnings({ warnings }: { warnings: S["DayWarning"][] }) {
  if (!warnings.length) return null;
  return (
    <ul aria-label="Availability warnings" className="space-y-1 text-sm">
      {warnings.map((w) => (
        <li key={w.event_date} className="text-danger flex gap-2">
          <CalendarX2 className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span>
            <span className="font-medium tabular-nums">{formatDate(w.event_date)}</span>{" "}
            {w.kind === "closed"
              ? "is a date you closed"
              : `is full: ${w.booked} of ${w.limit} ${w.limit === 1 ? "function" : "functions"} already booked`}
            {w.note ? ` (${w.note})` : ""}. You can still save.
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Last step of the booking wizard: everything entered, with a way back to each step, before saving. */
export function BookingReview({
  values,
  clientName,
  crewName,
  staffName,
  soloMode,
  clashes,
  dayWarnings = [],
  onEdit,
}: {
  values: BookingValues;
  clientName: string | undefined;
  crewName: (id: string) => string;
  staffName: (id: string) => string;
  soloMode: boolean;
  clashes: S["Clash"][];
  dayWarnings?: S["DayWarning"][];
  onEdit: (step: number) => void;
}) {
  const total = rupeesToPaise(values.total) ?? 0;
  const advance = rupeesToPaise(values.advance) ?? 0;
  const couple = [values.bride_name, values.groom_name].filter(Boolean).join(" & ");
  const phones = [values.couple_phone, values.couple_phone_2].filter(Boolean).join(", ");

  // Same gaps the server reminds about after a save; they never block saving.
  const gaps = [
    values.functions.some((f) => !f.event_date) && "Some functions have no date yet",
    values.functions.some((f) => !f.venue.trim()) && "Some functions have no venue yet",
    !soloMode &&
      values.functions.some((f) => f.crew_ids.length === 0 && f.staff_ids.length === 0) &&
      "Some functions have no crew yet",
  ].filter((gap): gap is string => Boolean(gap));

  return (
    <section aria-label="Booking review" className="space-y-4">
      {gaps.length || clashes.length || dayWarnings.length ? (
        <div className="bg-warning-subtle text-warning space-y-2 rounded-2xl px-5 py-4 text-sm" role="status">
          {gaps.length ? (
            <div className="flex gap-2">
              <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
              <p>
                <span className="font-medium">You can save now and fill these in later: </span>
                {gaps.join(" · ")}.
              </p>
            </div>
          ) : null}
          {clashes.length ? <ClashList clashes={clashes} /> : null}
          <DayWarnings warnings={dayWarnings} />
        </div>
      ) : null}

      <ReviewCard title="Booking" step={STEP.booking} onEdit={onEdit}>
        <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
          <Item label="Booking name" value={values.title} />
          <Item label="Client" value={clientName ?? "Client selected"} />
          <Item
            label="Stage"
            value={
              <Badge variant={values.status === "quoted" ? "warning" : "success"}>
                {values.status === "quoted" ? "Query" : "Booked"}
              </Badge>
            }
          />
          <Item label="Couple" value={couple} />
          <Item label="Couple's phone" value={phones} />
          <Item label="Package" value={values.package_name} />
          {values.notes.trim() ? <Item label="Notes" value={values.notes} wide /> : null}
        </dl>
      </ReviewCard>

      <ReviewCard title={`Functions (${values.functions.length})`} step={STEP.functions} onEdit={onEdit}>
        <ul aria-label="Function dates" className="divide-line divide-y text-sm">
          {values.functions.map((fn, index) => {
            const time = fn.start_time
              ? `${formatTime(fn.start_time)}${fn.end_time ? ` – ${formatTime(fn.end_time)}` : ""}`
              : null;
            const people = [...fn.crew_ids.map(crewName), ...fn.staff_ids.map(staffName)];
            return (
              <li
                key={index}
                className="grid gap-1 py-3 first:pt-0 last:pb-0 sm:grid-cols-[minmax(0,1fr)_auto] sm:gap-x-4"
              >
                <div className="min-w-0">
                  <p className="text-ink font-medium">{fn.name || `Function ${index + 1}`}</p>
                  <p className="text-ink-soft">
                    {fn.venue.trim() || <span className="text-ink-muted">Venue not added</span>}
                  </p>
                  <p className="text-ink-soft">
                    {people.length ? people.join(", ") : <span className="text-ink-muted">No crew yet</span>}
                  </p>
                </div>
                <div className="text-ink sm:text-right">
                  <p className="tabular-nums">
                    {fn.event_date ? (
                      formatDate(fn.event_date)
                    ) : (
                      <span className="text-ink-muted">Date to be decided</span>
                    )}
                  </p>
                  {time ? <p className="text-ink-soft tabular-nums">{time}</p> : null}
                  {fn.event_date && fn.date_tentative ? (
                    <Badge variant="warning" className="mt-1">
                      Tentative
                    </Badge>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ul>
      </ReviewCard>

      <ReviewCard title="Payment" step={STEP.payment} onEdit={onEdit}>
        <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-3">
          <Item
            label="Total"
            value={<span className="font-semibold tabular-nums">{formatPaise(total)}</span>}
          />
          <Item
            label="Advance"
            value={
              advance ? (
                <span className="tabular-nums">
                  {formatPaise(advance)} · {METHOD_LABELS[values.advance_method]}
                </span>
              ) : (
                "None yet"
              )
            }
          />
          <Item
            label="Balance"
            value={<span className="tabular-nums">{formatPaise(Math.max(total - advance, 0))}</span>}
          />
        </dl>
      </ReviewCard>

      <ReviewCard title="Day-of contacts" step={STEP.contacts} onEdit={onEdit}>
        {values.contacts.length ? (
          <ul className="text-ink grid gap-2 text-sm sm:grid-cols-2">
            {values.contacts.map((c, index) => (
              <li key={index}>
                <span className="font-medium">{c.name}</span>
                {c.relation ? <span className="text-ink-soft"> · {c.relation}</span> : null}
                <span className="text-ink-soft block tabular-nums">{c.phone}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-ink-muted text-sm">None added. The crew will call the couple.</p>
        )}
      </ReviewCard>
    </section>
  );
}
