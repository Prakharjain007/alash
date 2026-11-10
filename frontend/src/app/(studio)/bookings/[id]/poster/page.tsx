"use client";

import Link from "next/link";
import { use } from "react";

import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { useMe } from "@/features/auth/me-context";
import { useGallery } from "@/features/gallery/api";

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
      <article className="bg-surface border-line mx-auto flex aspect-[1/1.414] max-w-xl flex-col items-center justify-between rounded-lg border p-10 text-center print:border-0">
        <div>
          <p className="text-ink-soft">{me.active_studio?.name}</p>
          <h1 className="text-ink text-title mt-2 font-semibold">{g.title}</h1>
        </div>
        <div className="space-y-4">
          <p className="text-ink text-xl">Find your photos with a selfie</p>
          {/* eslint-disable-next-line @next/next/no-img-element -- generated QR SVG from the API */}
          <img
            src={`/api/v1/galleries/orders/${id}/qr.svg?target=guest`}
            alt="QR code for the guest photo link"
            className="mx-auto size-64"
          />
          <p className="text-ink-soft">Scan with your phone camera, or open the link and enter</p>
          <p className="font-display text-ink text-5xl font-semibold tracking-[0.2em]">{g.guest_code}</p>
        </div>
        <p className="text-ink-soft text-sm">
          Your selfie is used only to find your photos and is deleted right after.
        </p>
      </article>
    </div>
  );
}
