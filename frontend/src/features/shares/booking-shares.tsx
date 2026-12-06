"use client";

import { Send } from "lucide-react";
import Link from "next/link";

import { Section } from "@/components/layout/page";
import { buttonVariants } from "@/components/ui/button";

import { ShareList } from "./share-list";

/** On a booking's Photos tab: links made from photos on this computer, apart from the album. */
export function BookingShares({ orderId }: { orderId: string }) {
  return (
    <Section
      icon={Send}
      title="Shared links"
      description="Send a few photos without the gallery: tick them in a folder on this computer and only those upload. They never appear in the album or the selection."
      actions={
        <Link href={`/shares/new?order=${orderId}`} className={buttonVariants({ variant: "outline" })}>
          Share photos
        </Link>
      }
    >
      <ShareList orderId={orderId} emptyBody="Nothing shared from this booking yet." />
    </Section>
  );
}
