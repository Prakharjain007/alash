"use client";

import { Contact } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Panel, Section } from "@/components/layout/page";
import { PhoneActions } from "@/components/shared/phone-actions";
import { useCan } from "@/features/auth/me-context";
import { displayPhone } from "@/features/clients/people";
import type { S } from "@/features/studio-data";
import { formatDate } from "@/lib/format";

const EMPTY = <span className="text-ink-muted">—</span>;

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0 space-y-1">
      <dt className="text-ink-soft text-caption font-medium">{label}</dt>
      <dd className="text-ink text-sm wrap-anywhere">{children}</dd>
    </div>
  );
}

/** First and last function dates, and how many days are held for the booking. */
export function eventSpan(booking: S["OrderOut"]): { text: string; days: number } | null {
  const dates = [
    ...new Set(booking.functions.map((f) => f.event_date).filter((d): d is string => !!d)),
  ].sort();
  if (dates.length === 0) return null;
  const first = dates[0];
  const last = dates[dates.length - 1];
  return {
    text: first === last ? formatDate(first) : `${formatDate(first)} to ${formatDate(last)}`,
    days: dates.length,
  };
}

/** The booking at a glance: who the client is, how to reach them, when and what was booked. */
export function BookingFacts({ booking }: { booking: S["OrderOut"] }) {
  const can = useCan();
  const contacts = can("clients.read");
  const { client } = booking;
  const span = eventSpan(booking);
  const address = [client.address, client.city].filter((v) => v?.trim()).join(", ");
  const couple = [booking.bride_name, booking.groom_name].filter((v) => v?.trim()).join(" and ");
  return (
    <Section look="ruled" icon={Contact} id="booking-facts" title="Booking details">
      <Panel>
        <dl className="grid grid-cols-1 gap-x-6 gap-y-5 sm:grid-cols-2 lg:grid-cols-4">
          <Fact label="Client">
            {contacts ? (
              <Link
                href={`/clients/${client.id}`}
                className="text-burgundy font-medium underline-offset-4 hover:underline"
              >
                {client.full_name}
              </Link>
            ) : (
              client.full_name
            )}
          </Fact>
          {contacts ? (
            <>
              <Fact label="Mobile">
                {client.phone ? (
                  <PhoneActions
                    phone={client.phone}
                    display={displayPhone(client.phone)}
                    name={client.full_name}
                    className="-my-1.5"
                  />
                ) : (
                  EMPTY
                )}
              </Fact>
              <Fact label="Email">
                {client.email ? (
                  <a
                    href={`mailto:${client.email}`}
                    className="text-burgundy underline-offset-4 hover:underline"
                  >
                    {client.email}
                  </a>
                ) : (
                  EMPTY
                )}
              </Fact>
              <Fact label="Address">{address || EMPTY}</Fact>
            </>
          ) : null}
          <Fact label="Event dates">
            {span ? (
              <span className="tabular-nums">
                {span.text}
                <span className="text-ink-soft">
                  {" "}
                  ({span.days} {span.days === 1 ? "day" : "days"})
                </span>
              </span>
            ) : (
              <span className="text-warning font-medium">Date to be decided</span>
            )}
          </Fact>
          <Fact label="Package">{booking.package_name?.trim() || EMPTY}</Fact>
          <Fact label="Couple">{couple || EMPTY}</Fact>
          <Fact label="Booking number">
            <span className="tabular-nums">{booking.number}</span>
          </Fact>
        </dl>
      </Panel>
    </Section>
  );
}

/** The functions' venues, without repeats. */
function venues(booking: S["OrderOut"]): string[] {
  return booking.functions
    .map((f) => f.venue?.trim() ?? "")
    .filter((v, i, all) => v && all.findIndex((x) => x.toLowerCase() === v.toLowerCase()) === i);
}

/**
 * The booking's key facts in the header (owner request 2026-12-11): the couple, the client, the dates and
 * the venue, each under a small label so they read apart instead of running together.
 */
export function HeroFacts({ booking }: { booking: S["OrderOut"] }) {
  const can = useCan();
  const span = eventSpan(booking);
  const couple = [booking.bride_name, booking.groom_name].filter((v) => v?.trim()).join(" & ");
  const places = venues(booking);
  const { client } = booking;
  return (
    <dl className="border-line/70 mt-5 grid grid-cols-1 gap-x-6 gap-y-4 border-t pt-5 sm:grid-cols-2 lg:grid-cols-4">
      <div className="min-w-0 space-y-1">
        <dt className="text-champagne-deep text-caption font-semibold">Couple</dt>
        <dd className="font-display text-ink text-xl leading-6 font-bold wrap-anywhere">
          {couple || <span className="text-ink-muted font-sans text-sm font-normal">Not added yet</span>}
        </dd>
      </div>
      <div className="min-w-0 space-y-1">
        <dt className="text-champagne-deep text-caption font-semibold">Client</dt>
        <dd className="text-ink text-sm font-semibold wrap-anywhere">
          {can("clients.read") ? (
            <Link href={`/clients/${client.id}`} className="hover:underline hover:underline-offset-4">
              {client.full_name}
            </Link>
          ) : (
            client.full_name
          )}
          {can("clients.read") && client.phone ? (
            <span className="text-ink-soft block font-normal tabular-nums">{displayPhone(client.phone)}</span>
          ) : null}
        </dd>
      </div>
      <div className="min-w-0 space-y-1">
        <dt className="text-champagne-deep text-caption font-semibold">When</dt>
        <dd className="text-ink text-sm font-semibold tabular-nums">
          {span ? (
            <>
              {span.text}
              <span className="text-ink-soft block font-normal">
                {booking.functions.length} {booking.functions.length === 1 ? "function" : "functions"} ·{" "}
                {span.days} {span.days === 1 ? "day" : "days"}
              </span>
            </>
          ) : (
            <span className="text-warning">Dates to be decided</span>
          )}
        </dd>
      </div>
      <div className="min-w-0 space-y-1">
        <dt className="text-champagne-deep text-caption font-semibold">
          {places.length > 1 ? "Venues" : "Venue"}
        </dt>
        <dd className="text-ink text-sm font-semibold wrap-anywhere">
          {places.length ? (
            <>
              {places[0]}
              {places.length > 1 ? (
                <span className="text-ink-soft block font-normal">
                  +{places.length - 1} more: {places.slice(1).join(", ")}
                </span>
              ) : null}
            </>
          ) : (
            <span className="text-ink-muted font-normal">Not added yet</span>
          )}
        </dd>
      </div>
    </dl>
  );
}
