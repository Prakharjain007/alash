import type { Metadata } from "next";
import type { ReactNode } from "react";

import { CtaBand } from "@/components/marketing/cta-band";
import { MotionRoot } from "@/components/marketing/motion";
import { SiteFooter } from "@/components/marketing/site-footer";
import { SiteHeader } from "@/components/marketing/site-header";

/** The rest of the app stays out of search results; the marketing pages are meant to be found. */
export const metadata: Metadata = { robots: { index: true, follow: true } };

/**
 * The public marketing site in the app palette (owner decision 2026-11-17): light pages with
 * oxblood bands (`.tone-dark`) for the hero, the closing CTA and the footer.
 */
export default function MarketingLayout({ children }: { children: ReactNode }) {
  return (
    <MotionRoot>
      <div data-marketing className="bg-canvas text-fg flex min-h-dvh flex-col">
        <SiteHeader />
        <main id="main" tabIndex={-1} className="flex-1">
          {children}
        </main>
        <CtaBand />
        <SiteFooter />
      </div>
    </MotionRoot>
  );
}
