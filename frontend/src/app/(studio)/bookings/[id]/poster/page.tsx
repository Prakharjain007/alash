"use client";

import Link from "next/link";
import { use, useState } from "react";

import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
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

type Format = "a4" | "a5";

/** Printable QR for the venue: an A4 poster for the entrance or an A5 card for each table. Guests
 * scan the QR or type the 6-digit code. */
export default function PosterPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const me = useMe();
  const gallery = useGallery(id);
  const [format, setFormat] = useState<Format>("a4");
  const card = format === "a5";
  if (gallery.isPending) return <RowsSkeleton rows={4} />;
  if (gallery.isError) return <ErrorState error={gallery.error} onRetry={() => gallery.refetch()} />;
  const g = gallery.data;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3 print:hidden">
        <Link href={`/bookings/${id}?tab=gallery`} className={buttonVariants({ variant: "outline" })}>
          Back to gallery settings
        </Link>
        <Tabs value={format} onValueChange={(v) => setFormat(v as Format)}>
          <TabsList aria-label="Print size">
            <TabsTrigger value="a4">A4 poster</TabsTrigger>
            <TabsTrigger value="a5">A5 table card</TabsTrigger>
          </TabsList>
        </Tabs>
        <Button onClick={() => window.print()}>{card ? "Print table card" : "Print poster"}</Button>
        {!g.published || !g.ai_enabled ? (
          <p className="text-warning text-sm">
            Share the gallery and turn on selfie search before guests scan this.
          </p>
        ) : null}
      </div>
      {/* The printer gets the paper size; the page is one sheet with no browser margins. */}
      <style>{`@page { size: ${card ? "A5" : "A4"}; margin: 0; }`}</style>
      {/* The poster wears the event's gallery theme, like the guest pages it leads to. */}
      <article
        style={{ ...themeStyle(g.theme), printColorAdjust: "exact", WebkitPrintColorAdjust: "exact" }}
        className={cn(
          "relative isolate mx-auto flex aspect-[1/1.414] flex-col items-center justify-between overflow-hidden rounded-2xl border border-[var(--g-line)] text-center text-[var(--g-ink)] print:max-w-none print:rounded-none print:border-0",
          card ? "max-w-md px-7 py-8" : "max-w-xl px-10 py-12",
        )}
      >
        <ClientBackdrop contained />
        <div className="space-y-2">
          <ClientLabel>Find your photos</ClientLabel>
          <p className="text-[var(--g-soft)]">{me.active_studio?.name}</p>
          <h1 className={cn("font-semibold text-balance", card ? "font-display text-2xl" : "text-title")}>
            {g.title}
          </h1>
        </div>
        <div className={cn(CLIENT_CARD, card ? "space-y-3 px-6 py-5" : "space-y-4 px-8 py-7")}>
          <h2 className={cn("font-display font-semibold", card ? "text-xl" : "text-2xl")}>
            Find yours with a selfie
          </h2>
          {/* eslint-disable-next-line @next/next/no-img-element -- generated QR SVG from the API */}
          <img
            src={`/api/v1/galleries/orders/${id}/qr.svg?target=guest`}
            alt="QR code for the guest photo link"
            className={cn("mx-auto rounded-xl bg-white p-3", card ? "size-44" : "size-60")}
          />
          <ol className="mx-auto max-w-xs space-y-0.5 text-left text-sm text-[var(--g-soft)]">
            <li>1. Scan with your phone camera</li>
            <li>2. Agree and take a quick selfie</li>
            <li>3. See and save the photos you&apos;re in</li>
          </ol>
          <p className="text-sm text-[var(--g-soft)]">No camera app? Open the link and enter</p>
          <p
            className={cn(
              "font-display font-semibold tracking-[0.2em] tabular-nums",
              card ? "text-4xl" : "text-5xl",
            )}
          >
            {g.guest_code}
          </p>
        </div>
        <PrivateNote>Your selfie is used only to find your photos and is deleted right after</PrivateNote>
      </article>
    </div>
  );
}
