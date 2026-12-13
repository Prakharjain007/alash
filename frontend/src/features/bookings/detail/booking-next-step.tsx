"use client";

import { AlarmClock, CalendarClock, Images, ListTodo } from "lucide-react";
import Link from "next/link";

import { NextStep } from "@/components/shared/next-step";
import { Button, buttonVariants } from "@/components/ui/button";
import type { Capability } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { formatDate, formatPaise } from "@/lib/format";

export type BookingStep = "collect" | "details" | "deliver" | "next-up";

/**
 * What a confirmed booking needs next, from its own data only: overdue money first, then missing
 * details, then delivering photos once every function has happened, else the next function.
 * Queries and closed bookings have none (their header already carries the one action).
 */
export function bookingNextStep(
  booking: S["OrderOut"],
  today: string,
  can: (capability: Capability) => boolean,
): BookingStep | null {
  if (booking.status !== "confirmed") return null;
  if ((booking.overdue_paise ?? 0) > 0 && can("finance.read")) return "collect";
  if ((booking.missing ?? []).length > 0 && can("bookings.write")) return "details";
  const dates = booking.functions.map((f) => f.event_date).filter((d): d is string => !!d);
  if (dates.length > 0 && dates.every((d) => d < today) && can("media.manage")) return "deliver";
  if (dates.some((d) => d >= today)) return "next-up";
  return null;
}

/** True when the step carries its own primary action, so the header's buttons step down to outline. */
export function stepHasAction(step: BookingStep | null): boolean {
  return step === "collect" || step === "details" || step === "deliver";
}

function daysUntil(today: string, date: string): number {
  return Math.round((Date.parse(date) - Date.parse(today)) / 86_400_000);
}

export function BookingNextStep({
  booking,
  step,
  today,
  onEditDetails,
}: {
  booking: S["OrderOut"];
  step: BookingStep;
  today: string;
  onEditDetails: () => void;
}) {
  const base = `/bookings/${booking.id}`;
  if (step === "collect")
    return (
      <NextStep
        icon={AlarmClock}
        tone="danger"
        title={`Collect ${formatPaise(booking.overdue_paise)} overdue`}
        body={
          booking.overdue_since
            ? `It was due on ${formatDate(booking.overdue_since)}. Record it when it arrives, or send a reminder.`
            : "Record it when it arrives, or send a reminder."
        }
        action={
          <Link href={`${base}?tab=money`} className={buttonVariants()}>
            Collect payment
          </Link>
        }
      />
    );
  if (step === "details")
    return (
      <NextStep
        icon={ListTodo}
        tone="warning"
        title="Fill in the missing details"
        body={`${(booking.missing ?? []).map((m) => m.message).join(". ")}.`}
        action={<Button onClick={onEditDetails}>Fill in details</Button>}
      />
    );
  if (step === "deliver")
    return (
      <NextStep
        icon={Images}
        tone="peacock"
        title="Every function is done: deliver the photos"
        body="Upload the edited photos, then share the gallery so the family can pick their album."
        action={
          <Link href={`${base}?tab=selection`} className={buttonVariants()}>
            Open album selection
          </Link>
        }
      />
    );
  const next = booking.functions.find((f) => f.event_date && f.event_date >= today);
  if (!next?.event_date) return null;
  const days = daysUntil(today, next.event_date);
  const when = days === 0 ? "today" : days === 1 ? "tomorrow" : `in ${days} days`;
  return (
    <NextStep
      icon={CalendarClock}
      label="Up next"
      title={`${next.name} ${when}`}
      body={`${formatDate(next.event_date)}${next.venue ? ` at ${next.venue}` : ""}.`}
    />
  );
}
