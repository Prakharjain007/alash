import Link from "next/link";

import { BrowserFrame, PhoneFrame } from "@/components/marketing/frames";
import { PointerTilt } from "@/components/marketing/motion";
import { PatternBackdrop } from "@/components/marketing/patterns";
import { SectionLabel, ctaPrimary, ctaSecondary } from "@/components/marketing/section";
import { CoupleArt } from "@/components/marketing/wedding-art";
import { CTA } from "@/features/marketing/site";

/**
 * The landing hero on oxblood: the brand line as the page's one h1, then the real app (dashboard
 * and today's agenda on a phone) with a gallery cover card drawn in wedding line art. The whole
 * stack leans towards the pointer on desktop.
 */
export function Hero() {
  return (
    <section
      aria-labelledby="page-title"
      className="tone-dark relative isolate overflow-x-clip pt-36 pb-28 lg:pt-44 lg:pb-36"
    >
      <PatternBackdrop kind="grid" />
      <div className="max-w-page mx-auto grid items-center gap-20 px-4 sm:px-6 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] lg:gap-12 lg:px-10">
        <div>
          <SectionLabel className="mb-7">For Indian wedding photography studios</SectionLabel>
          <h1
            id="page-title"
            className="text-fg text-6xl leading-[0.98] font-semibold text-balance sm:text-7xl xl:text-8xl"
          >
            Book. Capture. Deliver.
          </h1>
          <p className="text-fg-soft mt-7 max-w-xl text-base leading-7 text-pretty sm:text-lg sm:leading-8">
            Studio Slate runs a wedding studio in one place: function dates and crew, quotations, the
            family&apos;s album selection and guest face search. Your originals stay in your own Google Drive.
          </p>
          <div className="mt-9 flex flex-wrap items-center gap-3">
            <Link href={CTA.trial.href} className={ctaPrimary}>
              {CTA.trial.label}
            </Link>
            <Link href="#value" className={ctaSecondary}>
              See what it saves
            </Link>
          </div>
        </div>

        <PointerTilt max={4} className="relative">
          <BrowserFrame screen="dashboard" priority />
          <PhoneFrame
            screen="todayPhone"
            className="absolute -bottom-14 -left-4 hidden w-36 max-w-none rounded-[1.6rem] p-1.5 sm:block lg:-left-10 lg:w-40"
          />
          <figure className="bg-canvas-high border-canvas-line shadow-overlay absolute -top-12 -right-2 hidden w-44 rounded-2xl border p-3 sm:block lg:-right-6 lg:w-52">
            <div className="bg-canvas rounded-xl px-3 pt-4">
              <CoupleArt className="h-auto w-full" />
            </div>
            <figcaption className="px-1 pt-3">
              <span className="font-display text-fg block text-lg leading-6 font-semibold">
                Ananya &amp; Siddharth
              </span>
              <span className="text-fg-muted block text-xs">Gallery ready for selection</span>
            </figcaption>
          </figure>
        </PointerTilt>
      </div>
    </section>
  );
}
