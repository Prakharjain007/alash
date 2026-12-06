import { ArrowUpRight, Camera, Heart } from "lucide-react";
import Link from "next/link";

import { MarketingSection } from "@/components/marketing/section";
import { CoupleArt } from "@/components/marketing/wedding-art";

import { Hero } from "./hero";
import { Showcase } from "./showcase";
import { Value } from "./value";

/**
 * The public landing page (docs/design/MARKETING_SITE.md): the brand line over the real product,
 * what it saves as infographics, one band per focus feature with a demo to try, then the two
 * audiences. The comparison lives on /why-studio-slate and prices on /pricing. The layout adds
 * the closing call to action.
 */

const AUDIENCES = [
  {
    href: "/for-studios",
    icon: Camera,
    title: "For studios and photographers",
    line: "What owners, managers, photographers and editors each get, and what your freelance crew never has to do.",
  },
  {
    href: "/for-guests",
    icon: Heart,
    title: "For couples, families and guests",
    line: "How the family picks the album, and how every guest finds their own photos with a selfie.",
  },
];

export function Home() {
  return (
    <>
      <Hero />

      <MarketingSection
        id="value"
        tone="raised"
        title="Less typing, less chasing, fewer missed dates"
        lede="What a season looks like when every wedding lives in one record."
      >
        <Value />
      </MarketingSection>

      <Showcase />

      <MarketingSection
        id="audiences"
        tone="raised"
        title="Made for everyone at the wedding"
        lede="The studio runs it. The family and the guests only ever open a link."
      >
        <ul className="grid gap-5 md:grid-cols-2">
          {AUDIENCES.map((a) => (
            <li key={a.href}>
              <Link
                href={a.href}
                className="group glass lift relative isolate flex h-full flex-col overflow-hidden rounded-3xl p-7 sm:p-9"
              >
                <CoupleArt className="pointer-events-none absolute -right-8 -bottom-10 -z-10 w-48 opacity-25 transition-opacity group-hover:opacity-40 sm:w-56" />
                <span className="bg-site-accent text-canvas grid size-12 place-items-center rounded-xl">
                  <a.icon aria-hidden className="size-5" strokeWidth={1.8} />
                </span>
                <span className="font-display text-fg mt-8 block max-w-sm text-3xl leading-9 font-semibold">
                  {a.title}
                </span>
                <span className="text-fg-soft mt-3 block max-w-md text-base leading-7">{a.line}</span>
                <span className="text-site-accent mt-auto inline-flex items-center gap-1.5 pt-10 text-sm font-semibold">
                  Read more
                  <ArrowUpRight
                    aria-hidden
                    className="size-4 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
                  />
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </MarketingSection>
    </>
  );
}
