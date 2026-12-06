import { ArrowUpRight, Check, Plus } from "lucide-react";
import Link from "next/link";

import { PointerTilt } from "@/components/marketing/motion";
import { MarketingSection, PageHero } from "@/components/marketing/section";
import { FEATURES } from "@/features/marketing/site";

import { FEATURE_PAGES } from "./content";
import { MORE_FEATURES } from "./more-features";
import { CARD_ART } from "./card-art";

/**
 * /features: the four focus features as info cards linking to their pages, then everything else once, in
 * accordion tables. Smaller features never get their own card or page (owner decision 2026-11-17).
 */
export function FeaturesHub() {
  return (
    <>
      <PageHero
        title="Built around four jobs."
        lede="Guest face search, the family's photo selection, quotations and event dates each have their own page. Everything else Studio Slate does is listed below, grouped by area."
        align="start"
        secondary={{ href: "#everything", label: "See everything else" }}
        className="pb-12 lg:pb-16"
      />

      <section aria-labelledby="main-features" className="py-16 lg:py-24">
        <h2 id="main-features" className="sr-only">
          The four main features
        </h2>
        <ul className="max-w-page mx-auto grid gap-6 px-4 sm:px-6 md:grid-cols-2 lg:px-10">
          {FEATURES.map((f) => {
            const Art = CARD_ART[f.slug];
            return (
              <li key={f.slug}>
                <PointerTilt max={3} className="h-full">
                  <Link
                    href={f.href}
                    className="group glass lift flex h-full flex-col overflow-hidden rounded-3xl"
                  >
                    {/* A custom infographic of the feature's idea. */}
                    <div
                      aria-hidden
                      className="bg-canvas-raised flex h-60 items-center justify-center overflow-hidden px-6 sm:h-64 sm:px-8"
                    >
                      <div className="transition-transform duration-500 ease-[cubic-bezier(0.16,1,0.3,1)] group-hover:scale-[1.04]">
                        <Art />
                      </div>
                    </div>
                    <span className="flex flex-1 flex-col p-6 sm:p-8">
                      <span className="flex items-center justify-between gap-4">
                        <span className="flex items-center gap-3">
                          <span className="bg-site-accent text-canvas grid size-10 shrink-0 place-items-center rounded-xl">
                            <f.icon aria-hidden className="size-5" strokeWidth={1.8} />
                          </span>
                          <span className="font-display text-fg text-3xl leading-9 font-semibold">
                            {f.name}
                          </span>
                        </span>
                        <ArrowUpRight
                          aria-hidden
                          className="text-fg-muted group-hover:text-site-accent size-5 shrink-0 transition-colors"
                        />
                      </span>
                      <span className="text-fg-soft mt-3 block text-base leading-7">{f.line}</span>
                      <span className="sr-only">Covers: </span>
                      <span className="border-canvas-line mt-5 block space-y-2.5 border-t pt-5">
                        {FEATURE_PAGES[f.slug].blocks.map((b) => (
                          <span key={b.title} className="text-fg flex gap-3 text-sm leading-6">
                            <Check
                              aria-hidden
                              className="text-site-accent mt-1 size-4 shrink-0"
                              strokeWidth={2.2}
                            />
                            {b.title}
                          </span>
                        ))}
                      </span>
                      <span className="text-site-accent mt-auto pt-7 text-sm font-semibold">See how it works</span>
                    </span>
                  </Link>
                </PointerTilt>
              </li>
            );
          })}
        </ul>
      </section>

      <MarketingSection
        id="everything"
        tone="raised"
        title="Everything else that comes with it"
        lede="On every plan, with nothing to switch on."
        width="detail"
      >
        <div className="space-y-3">
          {MORE_FEATURES.map((g, gi) => (
            <details
              key={g.title}
              name="more-features"
              open={gi === 0}
              className="glass group/acc acc overflow-hidden rounded-2xl"
            >
              <summary className="hover:bg-fg/[0.03] flex min-h-16 cursor-pointer list-none items-center gap-4 px-5 py-4 sm:px-6 [&::-webkit-details-marker]:hidden">
                <span className="font-display text-fg flex-1 text-2xl font-semibold">{g.title}</span>
                <span className="text-fg-soft text-sm tabular-nums">{g.rows.length} features</span>
                <span className="bg-site-accent text-canvas grid size-8 shrink-0 place-items-center rounded-full transition-transform duration-300 ease-out group-open/acc:rotate-45">
                  <Plus aria-hidden className="size-4" strokeWidth={2.4} />
                </span>
              </summary>
              <table className="w-full text-left text-sm">
                <caption className="sr-only">{g.title}</caption>
                <thead className="sr-only">
                  <tr>
                    <th scope="col">Feature</th>
                    <th scope="col">What it does</th>
                  </tr>
                </thead>
                <tbody>
                  {g.rows.map((r) => (
                    <tr
                      key={r.name}
                      className="border-canvas-line hover:bg-fg/[0.03] border-t transition-colors"
                    >
                      <th scope="row" className="text-fg w-[38%] px-5 py-3.5 align-top font-medium sm:px-6">
                        {r.name}
                      </th>
                      <td className="text-fg-soft px-5 py-3.5 leading-6 sm:px-6">{r.what}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          ))}
        </div>
      </MarketingSection>
    </>
  );
}
