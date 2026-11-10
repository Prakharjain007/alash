"use client";

import Link from "next/link";

import { Panel, Section } from "@/components/layout/page";
import { useCan } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";

import { useLockStatus } from "./api";
import { QuotationList } from "./quotation-list";

/** The booking's own quotation: upload, send on WhatsApp, revise, and turn into an invoice. */
export function BookingQuotation({ booking }: { booking: S["OrderOut"] }) {
  const can = useCan();
  const lock = useLockStatus(can("finance.read"));
  const unlocked = Boolean(lock.data && (!lock.data.passcode_set || lock.data.unlocked_until));
  if (!can("finance.read")) return null;
  if (lock.isPending) return null;
  if (!unlocked)
    return (
      <Panel>
        <p className="text-ink text-subsection font-semibold">Billing is locked</p>
        <p className="text-ink-soft mt-1 text-sm">
          <Link href="/billing" className="text-ink underline underline-offset-4">
            Unlock billing
          </Link>{" "}
          to see and send this booking&apos;s quotation.
        </p>
      </Panel>
    );
  return (
    <Section
      id="bq"
      title="Quotation"
      description={
        booking.status === "quoted"
          ? "Send the quotation on WhatsApp. When the family confirms, use Mark as booked at the top."
          : "The quotation for this wedding. The link you send always shows the latest version."
      }
    >
      <QuotationList
        clientId={booking.client.id}
        orderId={booking.id}
        phone={booking.couple_phone ?? booking.client.phone}
      />
    </Section>
  );
}
