import { Check, ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";

import { PageHero } from "@/components/marketing/section";
import { FEATURES } from "@/features/marketing/site";
import { cn } from "@/lib/utils";

import { FEATURE_ORDER, type FeaturePage } from "./content";
import { VisualView, isPhone } from "./visual";

function PagerLink({
  href,
  label,
  name,
  dir,
}: {
  href: string;
  label: string;
  name: string;
  dir: "prev" | "next";
}) {
  const Icon = dir === "prev" ? ChevronLeft : ChevronRight;
  return (
    <Link
      href={href}
      className={cn(
        "border-fg/10 hover:border-fg/25 group flex min-h-11 items-center gap-4 rounded-2xl border p-5 transition-colors",
        dir === "next" && "flex-row-reverse text-right",
      )}
    >
      <Icon aria-hidden className="text-site-accent size-5 shrink-0" />
      <span className="flex-1">
        <span className="text-fg-muted block text-xs">{label}</span>
        <span className="text-fg block text-base font-medium">{name}</span>
      </span>
    </Link>
  );
}

/**
 * One of the four feature pages: the claim, three blocks with the product beside them, and the
 * way to the next feature. The hands-on demo is on Home, linked from the hero.
 */
export function FeatureDetail({ page }: { page: FeaturePage }) {
  const i = FEATURE_ORDER.indexOf(page.slug);
  const feature = FEATURES[i];
  const prev = FEATURES[(i - 1 + FEATURES.length) % FEATURES.length];
  const next = FEATURES[(i + 1) % FEATURES.length];
  return (
    <>
      <PageHero
        label={feature.name}
        title={page.title}
        lede={page.lede}
        align="start"
        secondary={{ href: `/#feature-${page.slug}`, label: page.demo.title }}
      />

      <div className="max-w-page mx-auto space-y-24 px-4 py-24 sm:px-6 lg:space-y-32 lg:px-10 lg:py-32">
        {page.blocks.map((b, n) => (
          <section
            key={b.title}
            aria-labelledby={`block-${n}`}
            className="border-canvas-line grid items-center gap-10 border-t pt-16 first:border-t-0 first:pt-0 lg:grid-cols-2 lg:gap-16 lg:pt-24"
          >
            <div className={cn("max-w-xl", n % 2 === 1 && "lg:order-2")}>
              <h2
                id={`block-${n}`}
                className="text-fg text-4xl leading-[1.05] font-semibold text-balance sm:text-5xl"
              >
                {b.title}
              </h2>
              <p className="text-fg-muted border-canvas-line mt-5 border-l pl-4 text-sm leading-6">
                {b.today}
              </p>
              <p className="text-fg-soft mt-5 text-base leading-7 text-pretty sm:text-lg sm:leading-8">
                {b.body}
              </p>
              <ul className="mt-6 space-y-3">
                {b.points.map((p) => (
                  <li key={p} className="text-fg flex gap-3 text-sm leading-6">
                    <Check aria-hidden className="text-site-accent mt-1 size-4 shrink-0" strokeWidth={2.2} />
                    {p}
                  </li>
                ))}
              </ul>
            </div>
            <div className={cn(n % 2 === 1 && "lg:order-1", isPhone(b.visual) && "mx-auto w-full max-w-xs")}>
              <VisualView visual={b.visual} />
            </div>
          </section>
        ))}
      </div>

      <nav aria-label="More features" className="max-w-detail mx-auto px-4 py-20 sm:px-6 lg:px-10">
        <div className="grid gap-4 sm:grid-cols-2">
          <PagerLink href={prev.href} label="Previous" name={prev.name} dir="prev" />
          <PagerLink href={next.href} label="Next" name={next.name} dir="next" />
        </div>
      </nav>
    </>
  );
}
