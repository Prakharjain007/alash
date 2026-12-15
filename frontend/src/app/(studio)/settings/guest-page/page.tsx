"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { PageHeader } from "@/components/layout/page";
import { RowsSkeleton } from "@/components/shared/states";
import { GuestBrandEditor } from "@/features/guest-brand/editor";

/** The guest face-search pages' look: the studio's, or one event's with ?event=<booking id>. */
export default function GuestPageSettings() {
  return (
    <Suspense fallback={<RowsSkeleton rows={6} />}>
      <GuestPage />
    </Suspense>
  );
}

function GuestPage() {
  const orderId = useSearchParams().get("event") ?? undefined;
  return (
    <>
      <PageHeader
        title={orderId ? "This event's Spotlight page" : "Spotlight page"}
        back={orderId ? { href: `/bookings/${orderId}`, label: "Back to the booking" } : undefined}
        description={
          orderId
            ? "How the Spotlight page looks for this event's guests."
            : "The page guests open from the QR poster to find their photos. Your name and logo come from Studio details; here you choose how it looks. Every event uses this look unless you give it its own."
        }
      />
      <GuestBrandEditor orderId={orderId} />
    </>
  );
}
