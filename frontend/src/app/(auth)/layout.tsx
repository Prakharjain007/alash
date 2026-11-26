import { CalendarDays, Images, ReceiptText, ScanFace, type LucideIcon } from "lucide-react";
import Image from "next/image";
import type { ReactNode } from "react";

import { BrandLockup } from "@/components/layout/brand";
import { LegalLinks } from "@/components/layout/legal";

import { AuthSwitch } from "./auth-switch";

/** What the platform does, in the studio's words. Not a sequence, so no numbers. */
const POINTS: { icon: LucideIcon; text: string }[] = [
  { icon: CalendarDays, text: "Bookings and crew on one calendar, with clash warnings" },
  { icon: ReceiptText, text: "Quotations and GST invoices, versioned and ready to send" },
  { icon: Images, text: "Families pick their album photos from a private gallery" },
  { icon: ScanFace, text: "Guests find every photo of themselves with one selfie" },
];

/**
 * Split screen. The brand image (AI-generated brand art, not a client photo) sits under an oxblood
 * scrim and dissolves into the ivory workspace: to the right on wide screens, downwards on phones,
 * where it is a short band the form card overlaps. The sign-in/sign-up switch lives once, at the
 * foot of the form card.
 */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="bg-paper grid min-h-dvh grid-rows-[auto_1fr] lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:grid-rows-1">
      <aside className="bg-oxblood text-paper relative isolate flex h-60 flex-col gap-3 overflow-hidden px-4 pt-5 sm:h-64 sm:px-6 sm:pt-6 lg:h-auto lg:justify-between lg:gap-10 lg:p-10 lg:pr-36 xl:p-12 xl:pr-44">
        <Image
          src="/brand/signup-hero.webp"
          alt=""
          fill
          priority
          sizes="(min-width: 1024px) 46vw, 100vw"
          className="-z-10 object-cover object-[35%_center]"
        />
        {/* Scrim so the ivory text keeps 4.5:1 contrast over any part of the photo. */}
        <div
          className="bg-oxblood/55 lg:from-oxblood lg:via-oxblood/70 lg:to-oxblood/25 absolute inset-0 -z-10 lg:bg-transparent lg:bg-linear-to-t"
          aria-hidden
        />
        {/* The image melts into the page: down on phones, sideways on wide screens. */}
        <div
          className="to-paper absolute inset-x-0 bottom-0 -z-10 h-32 bg-linear-to-b from-transparent lg:inset-x-auto lg:inset-y-0 lg:right-0 lg:h-auto lg:w-40 lg:bg-linear-to-r xl:w-48"
          aria-hidden
        />
        <BrandLockup onDark size="lg" href="/" />
        <p className="font-display max-w-xs text-2xl leading-tight font-semibold text-balance lg:hidden">
          From the first booking to the last photo.
        </p>
        <div className="mt-auto hidden space-y-8 lg:block">
          <div className="max-w-lg space-y-4">
            <p className="font-display text-display leading-[1.05] font-semibold text-balance">
              From the first booking to the last photo.
            </p>
            <p className="text-paper/80 max-w-md text-base">
              One place to run a wedding studio: the business behind every function, and the photos your
              clients and their guests are waiting for.
            </p>
          </div>
          <ul className="max-w-md space-y-3.5 text-sm">
            {POINTS.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3">
                <span className="border-champagne/40 flex size-8 shrink-0 items-center justify-center rounded-full border">
                  <Icon className="text-champagne size-4" aria-hidden />
                </span>
                <span className="text-paper/90">{text}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-paper/70 text-caption hidden lg:block">
          Made for Indian wedding and event photography studios.
        </p>
      </aside>
      <main id="main" className="relative z-10 flex flex-col px-4 pb-6 sm:px-6 lg:min-h-dvh lg:px-10 lg:py-6">
        <div className="-mt-16 flex flex-1 items-start justify-center sm:-mt-20 lg:mt-0 lg:items-center lg:py-8">
          <div className="bg-surface border-line shadow-card w-full max-w-md rounded-2xl border p-5 sm:p-8">
            {children}
            <AuthSwitch />
          </div>
        </div>
        <LegalLinks className="text-ink-muted text-caption justify-center pt-6" />
      </main>
    </div>
  );
}
