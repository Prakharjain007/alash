import Link from "next/link";

import { SlateGlyph } from "@/components/layout/brand";
import { LegalLinks } from "@/components/layout/legal";
import { FOOTER_GROUPS } from "@/features/marketing/site";
import { PRODUCT_NAME } from "@/lib/brand";
import { LEGAL } from "@/lib/legal";

export function SiteFooter() {
  return (
    <footer className="tone-dark border-canvas-line border-t">
      <div className="max-w-page mx-auto grid gap-12 px-4 py-20 sm:px-6 md:grid-cols-[minmax(0,1.3fr)_repeat(3,minmax(0,1fr))] lg:px-10">
        <div className="max-w-xs">
          <Link href="/" aria-label={`${PRODUCT_NAME} home`} className="inline-flex items-center gap-2.5">
            <SlateGlyph className="text-site-accent size-7" />
            <span className="font-display text-fg text-2xl leading-none font-semibold">{PRODUCT_NAME}</span>
          </Link>
          <p className="text-fg-soft mt-4 text-sm leading-6">
            Bookings, billing, album selection and guest photo delivery for Indian wedding photography
            studios.
          </p>
        </div>
        {FOOTER_GROUPS.map((group) => (
          <nav key={group.title} aria-label={group.title}>
            <h2 className="text-fg font-sans text-sm font-semibold">{group.title}</h2>
            <ul className="mt-4 space-y-3 text-sm">
              {group.links.map((l) => (
                <li key={l.href}>
                  <Link href={l.href} className="text-fg-soft hover:text-site-accent transition-colors">
                    {l.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="border-canvas-line border-t">
        <div className="max-w-page text-fg-muted [&_a:hover]:text-fg mx-auto flex flex-wrap items-center justify-between gap-4 px-4 py-6 text-sm sm:px-6 lg:px-10">
          <span>{LEGAL.entity}</span>
          <LegalLinks />
        </div>
      </div>
    </footer>
  );
}
