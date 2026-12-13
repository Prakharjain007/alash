"use client";

import { AlarmClock, CircleCheck, Hourglass, IndianRupee } from "lucide-react";
import Link from "next/link";

import { Section } from "@/components/layout/page";
import { Stat, StatGroup } from "@/components/shared/stat";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import { useStudio, type S } from "@/features/studio-data";
import { formatDate, formatPaise, whatsappLink } from "@/lib/format";
import { fillTemplate, firstName, templateFor } from "@/lib/message-templates";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

type PaymentState = { label: string; variant: "danger" | "warning" | "success" };

/** Where the money stands, for the header badge. Null when there is nothing to say (or no access). */
export function paymentState(booking: S["OrderOut"]): PaymentState | null {
  const { total_amount_paise: total, paid_paise: paid, balance_paise: balance } = booking;
  if (total === null || paid === null || balance === null) return null;
  if (booking.status !== "confirmed" && booking.status !== "completed") return null;
  if ((booking.overdue_paise ?? 0) > 0) return { label: "Payment overdue", variant: "danger" };
  if (total > 0 && balance <= 0) return { label: "Paid in full", variant: "success" };
  if (paid <= 0) return { label: "No payment yet", variant: "warning" };
  if (balance > 0) return { label: "Balance due", variant: "warning" };
  return null;
}

export function PaymentBadge({ booking }: { booking: S["OrderOut"] }) {
  const state = paymentState(booking);
  return state ? <Badge variant={state.variant}>{state.label}</Badge> : null;
}

/** True when a reminder makes sense: an open booking with money still owed. */
export function canRemind(booking: S["OrderOut"]): boolean {
  return (
    (booking.balance_paise ?? 0) > 0 && (booking.status === "confirmed" || booking.status === "completed")
  );
}

/**
 * A polite balance reminder in the studio's own wording (Settings, Messages), opened in WhatsApp
 * on the studio's phone. A share link, not a paid template: nothing is sent by us.
 */
export function RemindButton({ booking }: { booking: S["OrderOut"] }) {
  const studio = useStudio().data;
  const message = fillTemplate(templateFor(studio?.message_templates, "payment_reminder"), {
    name: firstName(booking.client.full_name),
    studio: studio?.name,
    booking: booking.title,
    total: formatPaise(booking.total_amount_paise),
    received: (booking.paid_paise ?? 0) > 0 ? formatPaise(booking.paid_paise) : null,
    balance: formatPaise(booking.balance_paise),
  });
  const phone = booking.client.phone ?? booking.couple_phone;
  const href = phone ? whatsappLink(phone, message) : `https://wa.me/?text=${encodeURIComponent(message)}`;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className={buttonVariants({ variant: "outline" })}
    >
      <WhatsAppIcon className="text-success size-4" aria-hidden /> Remind on WhatsApp
    </a>
  );
}

/** Booking value, received (with %), balance and overdue, with the reminder beside them. */
export function PaymentSummary({ booking, onMoneyTab }: { booking: S["OrderOut"]; onMoneyTab: boolean }) {
  const can = useCan();
  const total = booking.total_amount_paise ?? 0;
  const paid = booking.paid_paise ?? 0;
  const balance = booking.balance_paise ?? 0;
  const overdue = booking.overdue_paise ?? 0;
  const pct = total > 0 ? Math.min(100, Math.floor((paid / total) * 100)) : null;
  // The Money tab has its own Remind and Record payment beside the payments list.
  const actions =
    !onMoneyTab && canRemind(booking) ? (
      <>
        <RemindButton booking={booking} />
        {can("billing.manage") ? (
          <Link href={`/bookings/${booking.id}?tab=money`} className={buttonVariants({ variant: "outline" })}>
            Record payment
          </Link>
        ) : null}
      </>
    ) : null;
  return (
    <Section look="band" icon={IndianRupee} tone="gold" id="key-figures" title="Payment" actions={actions}>
      <StatGroup columns={4}>
        <Stat
          featured={balance <= 0}
          icon={IndianRupee}
          accent="gold"
          label="Total"
          hint={booking.package_name ?? undefined}
          value={formatPaise(booking.total_amount_paise)}
        />
        <Stat
          icon={CircleCheck}
          label="Received"
          value={formatPaise(booking.paid_paise)}
          hint={pct === null ? undefined : `${pct}% of the total`}
          tone="success"
          progress={pct === null ? undefined : { value: pct, label: "Share of the total received" }}
        />
        <Stat
          featured={balance > 0}
          icon={Hourglass}
          label="Balance due"
          value={formatPaise(booking.balance_paise)}
          tone={balance > 0 ? "warning" : "default"}
        />
        <Stat
          icon={AlarmClock}
          label="Overdue"
          value={formatPaise(overdue)}
          hint={
            overdue > 0 && booking.overdue_since
              ? `Was due ${formatDate(booking.overdue_since)}`
              : "Nothing past its due date"
          }
          tone={overdue > 0 ? "danger" : "default"}
        />
      </StatGroup>
    </Section>
  );
}
