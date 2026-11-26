import Link from "next/link";

import { CTA } from "@/features/marketing/site";

import { GlassPanel } from "./glass-panel";
import { ctaPrimary, ctaSecondary } from "./section";

/** The closing call to action on every marketing page (rendered by the layout). */
export function CtaBand() {
  return (
    <section
      aria-labelledby="cta-band-title"
      className="bg-canvas relative isolate overflow-hidden px-4 py-24 sm:px-6 lg:px-10 lg:py-32"
    >
      <GlassPanel className="tone-dark max-w-detail mx-auto border-0 px-6 py-14 text-center sm:px-12 lg:py-20">
        <h2
          id="cta-band-title"
          className="text-fg mx-auto max-w-3xl text-4xl leading-[1.05] font-semibold text-balance sm:text-5xl lg:text-6xl"
        >
          Run your next wedding season from one place.
        </h2>
        <p className="text-fg-soft mx-auto mt-5 max-w-xl text-base leading-7 sm:text-lg sm:leading-8">
          Set up your studio in a few minutes. Your first booking, quotation and gallery are on us during the
          trial.
        </p>
        <div className="mt-9 flex flex-wrap justify-center gap-3">
          <Link href={CTA.trial.href} className={ctaPrimary}>
            {CTA.trial.label}
          </Link>
          <Link href={CTA.talk.href} className={ctaSecondary}>
            {CTA.talk.label}
          </Link>
        </div>
      </GlassPanel>
    </section>
  );
}
