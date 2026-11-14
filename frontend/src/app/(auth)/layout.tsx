import Image from "next/image";
import type { ReactNode } from "react";

import { BrandLockup } from "@/components/layout/brand";
import { LegalLinks } from "@/components/layout/legal";

import { AuthSwitch } from "./auth-switch";

/** What the platform does, in the studio's words. Not a sequence, so no numbers. */
const POINTS = [
  "Bookings and crew on one calendar, with clash warnings",
  "Quotations and GST invoices, versioned and ready to send",
  "Families pick their album photos from a private gallery",
  "Guests find every photo of themselves with one selfie",
];

/**
 * Split screen. Left (wide screens): a photographer-at-work image (AI-generated brand art, not a client
 * photo) under an oxblood scrim, with the platform story. Phones skip the image to stay light.
 * Right: a top bar with the sign-in/sign-up switch, then the form card.
 */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="bg-paper grid min-h-dvh lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="bg-oxblood text-paper relative hidden flex-col justify-between gap-10 overflow-hidden p-10 lg:flex xl:p-12">
        <Image
          src="/brand/signup-hero.webp"
          alt=""
          fill
          priority
          sizes="(min-width: 1024px) 46vw, 0px"
          className="object-cover object-[35%_center]"
        />
        {/* Scrim so the text keeps 4.5:1 contrast over any part of the photo. */}
        <div
          className="from-oxblood via-oxblood/70 to-oxblood/25 absolute inset-0 bg-linear-to-t"
          aria-hidden
        />
        <BrandLockup onDark size="lg" href="/register" className="relative" />
        <div className="relative mt-auto space-y-8">
          <div className="max-w-lg space-y-4">
            <p className="font-display text-display leading-[1.05] font-semibold text-balance">
              From the first booking to the last photo.
            </p>
            <p className="text-paper/80 max-w-md text-base">
              One place to run a wedding studio: the business behind every function, and the photos your
              clients and their guests are waiting for.
            </p>
          </div>
          <ul className="max-w-md space-y-3 text-sm">
            {POINTS.map((point) => (
              <li key={point} className="flex gap-3">
                <span className="bg-champagne mt-2 size-1.5 shrink-0 rounded-full" aria-hidden />
                <span className="text-paper/90">{point}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-paper/70 text-caption relative">
          Made for Indian wedding and event photography studios.
        </p>
      </aside>
      <main id="main" className="flex min-h-dvh flex-col px-4 py-6 sm:px-6 lg:px-10">
        <div className="flex items-center justify-between gap-4 lg:justify-end">
          <BrandLockup size="sm" href="/register" className="whitespace-nowrap lg:hidden" />
          <AuthSwitch />
        </div>
        <div className="flex flex-1 items-center justify-center py-8">
          <div className="bg-surface border-line shadow-card w-full max-w-md rounded-2xl border p-6 sm:p-8">
            {children}
          </div>
        </div>
        <LegalLinks className="text-ink-muted text-caption justify-center" />
      </main>
    </div>
  );
}
