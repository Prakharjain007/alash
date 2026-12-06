"use client";

import { CalendarHeart, Check, Images, ScanFace, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { GlassCard } from "@/components/marketing/glass";

import { ctaPrimary, ctaSecondary } from "@/components/marketing/section";
import { CTA } from "@/features/marketing/site";
import { cn } from "@/lib/utils";

import {
  aiLimit,
  featuredIndex,
  galleryLength,
  intervalLabel,
  intervalSentence,
  intervalsOf,
  liveLimit,
  priceView,
  type Plan,
} from "./plan-format";

/**
 * Plan cards from the catalogue. The middle plan is featured: lifted on a accent border.
 * A billing toggle appears only when the catalogue really has more
 * than one interval; otherwise the interval is stated in words. Every CTA starts the trial: the
 * plan itself is picked during setup.
 */
export function PlanCards({ plans, trialDays }: { plans: Plan[]; trialDays: number }) {
  const intervals = intervalsOf(plans);
  const [interval, setActive] = useState(intervals.includes("year") ? "year" : intervals[0]);
  const shown = intervals.length > 1 ? plans.filter((p) => p.interval === interval) : plans;
  const featured = featuredIndex(shown.length);

  return (
    <div>
      <div className="flex flex-col items-center gap-3 text-center">
        {intervals.length > 1 ? (
          <div role="group" aria-label="Billing interval" className="glass inline-flex rounded-full p-1">
            {intervals.map((i) => (
              <button
                key={i}
                type="button"
                aria-pressed={interval === i}
                onClick={() => setActive(i)}
                className={cn(
                  "min-h-11 rounded-full px-5 text-sm font-medium transition-colors duration-200",
                  interval === i ? "bg-fg text-canvas" : "text-fg-soft hover:text-fg",
                )}
              >
                {intervalLabel(i)}
              </button>
            ))}
          </div>
        ) : (
          <p className="text-fg-soft text-sm">
            Every plan is billed {intervalSentence(intervals[0])}. Prices are before GST.
          </p>
        )}
      </div>

      <ul
        className={cn(
          "mx-auto mt-12 grid max-w-xl items-stretch gap-6 lg:mt-20 lg:max-w-none lg:gap-5",
          shown.length >= 3 && "lg:grid-cols-3",
          shown.length === 2 && "lg:mx-auto lg:max-w-4xl lg:grid-cols-2",
          shown.length >= 4 && "lg:grid-cols-4",
        )}
      >
        {shown.map((p, i) =>
          i === featured ? (
            <li key={p.id} className="relative z-10 flex lg:-my-4">
              <GlassCard className="border-site-accent/60 bg-canvas-raised flex w-full flex-col p-7 sm:p-8 lg:py-12">
                <PlanBody plan={p} trialDays={trialDays} featured />
              </GlassCard>
            </li>
          ) : (
            <li key={p.id} className="flex">
              <GlassCard className="flex w-full flex-col p-7 sm:p-8">
                <PlanBody plan={p} trialDays={trialDays} />
              </GlassCard>
            </li>
          ),
        )}
      </ul>
    </div>
  );
}

function PlanBody({
  plan: p,
  trialDays,
  featured = false,
}: {
  plan: Plan;
  trialDays: number;
  featured?: boolean;
}) {
  const price = priceView(p);
  const limits: { icon: LucideIcon; label: string; value: string }[] = [
    { icon: CalendarHeart, label: "Weddings live at once", value: liveLimit(p) },
    { icon: ScanFace, label: "Guest face-search events", value: aiLimit(p) },
    { icon: Images, label: "Each gallery stays up", value: galleryLength(p.gallery_days) },
  ];

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-fg text-lg font-semibold">{p.name}</h3>
        {featured ? (
          <span className="bg-site-accent text-canvas rounded-full px-3 py-1 text-xs font-semibold">
            Recommended
          </span>
        ) : null}
      </div>
      {p.description ? <p className="text-fg-soft mt-2 text-sm leading-6">{p.description}</p> : null}

      <div className="mt-7 min-h-28">
        {price.kind === "tba" ? (
          <>
            <p className="font-display text-fg text-3xl leading-9 font-semibold sm:text-4xl sm:leading-10">
              Price to be announced
            </p>
            <p className="text-fg-muted mt-2 text-sm">
              Launch prices are coming.{" "}
              <Link href={CTA.talk.href} className="text-fg hover:text-site-accent underline underline-offset-4">
                {CTA.talk.label}
              </Link>
            </p>
          </>
        ) : price.kind === "free" ? (
          <>
            <p className="font-display text-fg text-6xl leading-none font-semibold">Free</p>
            <p className="text-fg-muted mt-3 text-sm">Nothing to pay, no GST</p>
          </>
        ) : (
          <>
            <p className="text-fg flex flex-wrap items-baseline gap-x-2">
              <span
                className={cn(
                  "font-display text-6xl leading-none font-semibold lining-nums tabular-nums",
                  featured && "text-site-accent",
                )}
              >
                {price.amount}
              </span>
              <span className="text-fg-soft text-sm">{price.per}</span>
            </p>
            <p className="text-fg-muted mt-3 text-sm tabular-nums">{price.gstLine}</p>
          </>
        )}
      </div>

      <dl className="border-canvas-line mt-7 space-y-4 border-t pt-6">
        {limits.map(({ icon: Icon, label, value }) => (
          <div key={label} className="flex items-center gap-3">
            <Icon aria-hidden className={cn("size-5 shrink-0", featured ? "text-site-accent" : "text-fg-soft")} />
            <dt className="text-fg-soft flex-1 text-sm">{label}</dt>
            <dd className="text-fg text-sm font-semibold tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      <p className="text-fg-soft mt-5 flex items-center gap-3 text-sm">
        <Check aria-hidden className="text-site-accent size-5 shrink-0" />
        Every feature, unlimited team members
      </p>

      <div className="mt-auto pt-8">
        <Link href={CTA.trial.href} className={cn(featured ? ctaPrimary : ctaSecondary, "w-full")}>
          {trialDays > 0 ? `Try ${p.name} free for ${trialDays} days` : CTA.trial.label}
        </Link>
      </div>
    </>
  );
}
