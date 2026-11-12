"use client";

import Link from "next/link";
import { use } from "react";

import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { useMe } from "@/features/auth/me-context";
import { useGallery } from "@/features/gallery/api";
import {
  CLIENT_CARD,
  ClientBackdrop,
  ClientLabel,
  PrivateNote,
  themeStyle,
} from "@/features/gallery/client/shared";
import { cn } from "@/lib/utils";

/** Printable A4 poster for the venue: guests scan the QR or type the 6-digit code. */
export default function PosterPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const me = useMe();
  const gallery = useGallery(id);
  if (gallery.isPending) return <RowsSkeleton rows={4} />;
  if (gallery.isError) return <ErrorState error={gallery.error} onRetry={() => gallery.refetch()} />;
  const g = gallery.data;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3 print:hidden">
        <Link href={`/bookings/${id}?tab=gallery`} className={buttonVariants({ variant: "outline" })}>
          Back to gallery settings
        </Link>
        <Button onClick={() => window.print()}>Print poster</Button>
        {!g.published || !g.ai_enabled ? (
          <p className="text-warning text-sm">
            Share the gallery and turn on selfie search before guests scan this.
          </p>
        ) : null}
      </div>
      {/* The poster wears the event's gallery theme, like the guest pages it leads to. */}
      <article
        style={{ ...themeStyle(g.theme), printColorAdjust: "exact", WebkitPrintColorAdjust: "exact" }}
        className="relative isolate mx-auto flex aspect-[1/1.414] max-w-xl flex-col items-center justify-between overflow-hidden rounded-2xl border border-[var(--g-line)] px-10 py-12 text-center text-[var(--g-ink)] print:max-w-none print:rounded-none print:border-0"
      >
        <ClientBackdrop contained />
        <div className="space-y-3">
          <ClientLabel>Find your photos</ClientLabel>
          <p className="text-[var(--g-soft)]">{me.active_studio?.name}</p>
          <h1 className="text-title font-semibold text-balance">{g.title}</h1>
        </div>
        <div className={cn(CLIENT_CARD, "space-y-4 px-8 py-7")}>
          <h2 className="font-display text-2xl font-semibold">Find yours with a selfie</h2>
          {/* eslint-disable-next-line @next/next/no-img-element -- generated QR SVG from the API */}
          <img
            src={`/api/v1/galleries/orders/${id}/qr.svg?target=guest`}
            alt="QR code for the guest photo link"
            className="mx-auto size-60 rounded-xl bg-white p-3"
          />
          <p className="text-sm text-[var(--g-soft)]">
            Scan with your phone camera, or open the link and enter
          </p>
          <p className="font-display text-5xl font-semibold tracking-[0.2em] tabular-nums">{g.guest_code}</p>
        </div>
        <PrivateNote>Your selfie is used only to find your photos and is deleted right after</PrivateNote>
      </article>
    </div>
  );
}
