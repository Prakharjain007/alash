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
        title={orderId ? "This event's guest page" : "Guest page"}
        back={orderId ? { href: `/bookings/${orderId}`, label: "Back to the booking" } : undefined}
        description={
          orderId
            ? "How the selfie search page looks for this event's guests."
            : "How the selfie search page looks to guests: the page they open from the QR poster. Every event uses this look unless you give it its own."
        }
      />
      <GuestBrandEditor orderId={orderId} />
    </>
  );
}
