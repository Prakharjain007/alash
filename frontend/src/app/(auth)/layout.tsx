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

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="bg-paper grid min-h-dvh grid-rows-[auto_1fr] lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:grid-rows-1">
      <aside
        data-dark-nav
        className="bg-oxblood text-paper relative isolate overflow-hidden px-4 py-4 sm:px-6 lg:flex lg:min-h-dvh lg:flex-col lg:justify-between lg:gap-10 lg:p-10 xl:p-12"
      >
        <Image
          src="/brand/signup-hero.webp"
          alt=""
          fill
          priority
          sizes="(min-width: 1024px) 46vw, 100vw"
          className="-z-10 hidden object-cover object-[35%_center] lg:block"
        />
        <div className="bg-oxblood/85 absolute inset-0 -z-10 hidden lg:block" aria-hidden />
        <BrandLockup onDark href="/" />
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
      <main id="main" tabIndex={-1} className="flex flex-col px-4 py-6 sm:px-6 lg:min-h-dvh lg:px-10">
        <div className="flex flex-1 items-start justify-center lg:items-center lg:py-8">
          <div className="bg-surface border-line shadow-card w-full max-w-md rounded-xl border p-5 sm:p-8">
            {children}
            <AuthSwitch />
          </div>
        </div>
        <LegalLinks className="text-ink-muted text-caption justify-center pt-6" />
      </main>
    </div>
  );
}
