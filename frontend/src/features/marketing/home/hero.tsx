import Link from "next/link";

import { BrowserFrame } from "@/components/marketing/frames";
import { ctaPrimary, ctaSecondary } from "@/components/marketing/section";
import { CTA } from "@/features/marketing/site";

export function Hero() {
  return (
    <section
      aria-labelledby="page-title"
      className="tone-dark relative isolate overflow-x-clip pt-28 pb-12 lg:pt-36 lg:pb-20"
    >
      <div className="max-w-page mx-auto grid items-center gap-9 px-4 sm:px-6 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] lg:gap-12 lg:px-10">
        <div>
          <h1
            id="page-title"
            className="text-fg text-5xl leading-[1.02] font-semibold text-balance sm:text-6xl"
          >
            Run your wedding photography studio
          </h1>
          <p className="text-fg-soft mt-7 max-w-xl text-base leading-7 text-pretty sm:text-lg sm:leading-8">
            Plan functions and crew, send quotes and invoices, and share photos with families and guests.
            Your originals stay in your own Google Drive.
          </p>
          <div className="mt-9 flex flex-wrap items-center gap-3">
            <Link href={CTA.trial.href} className={ctaPrimary}>
              {CTA.trial.label}
            </Link>
            <Link href="#value" className={ctaSecondary}>
              Explore the workflow
            </Link>
          </div>
        </div>

        <BrowserFrame screen="dashboard" priority />
      </div>
    </section>
  );
}
