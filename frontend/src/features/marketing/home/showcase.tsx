"use client";

import { ArrowUpRight, Check, Eye, MousePointerClick } from "lucide-react";
import Link from "next/link";
import { useId, useState } from "react";

import { BrowserFrame } from "@/components/marketing/frames";
import { PointerTilt } from "@/components/marketing/motion";
import { FEATURE_PAGES, type Visual } from "@/features/marketing/features/content";
import { FeatureDemo } from "@/features/marketing/features/demos";
import { VisualView } from "@/features/marketing/features/visual";
import { FEATURES, type FeatureSlug } from "@/features/marketing/site";
import { cn } from "@/lib/utils";

/**
 * One section per focus feature on Home, all on the same ivory page, divided by hairlines. Each has a short
 * pitch and a two-way switch: the product as it looks (a real screenshot where the screen has no
 * photos, a drawn screen where it would) or a hands-on demo with sample data.
 */

const SHOWN: Record<FeatureSlug, { visual: Visual; pitch: string }> = {
  "face-search": {
    visual: { kind: "drawn", drawn: "guest-phone", device: "phone" },
    pitch: "A QR poster at the venue. Guests take a selfie and get the photos they are in, on WhatsApp.",
  },
  "photo-selection": {
    visual: { kind: "drawn", drawn: "selection", device: "phone" },
    pitch: "The family picks on their phones, within the package limit, before the deadline you set.",
  },
  quotations: {
    visual: { kind: "screen", screen: "quotation" },
    pitch: "Your packages and the booking fill the quotation. Send a version; turn it into a GST invoice.",
  },
  "event-dates": {
    visual: { kind: "screen", screen: "calendar" },
    pitch:
      "Every function on one calendar, tentative dates pencilled in, clashes flagged before you say yes.",
  },
};

function Switch({
  mode,
  onChange,
  controls,
}: {
  mode: "see" | "try";
  onChange: (m: "see" | "try") => void;
  controls: string;
}) {
  const opts = [
    { id: "see" as const, label: "See it in the app", icon: Eye },
    { id: "try" as const, label: "Try it yourself", icon: MousePointerClick },
  ];
  return (
    <div role="group" aria-label="Show" className="border-canvas-line inline-flex rounded-full border p-1">
      {opts.map((o) => (
        <button
          key={o.id}
          type="button"
          aria-pressed={mode === o.id}
          aria-controls={controls}
          onClick={() => onChange(o.id)}
          className={cn(
            "inline-flex h-10 items-center gap-2 rounded-full px-4 text-sm font-medium transition-colors",
            mode === o.id ? "bg-site-accent text-canvas" : "text-fg-soft hover:text-fg",
          )}
        >
          <o.icon aria-hidden className="size-4" />
          {o.label}
        </button>
      ))}
    </div>
  );
}

function FeatureBand({ slug }: { slug: FeatureSlug }) {
  const [mode, setMode] = useState<"see" | "try">("see");
  const panel = useId();
  const f = FEATURES.find((x) => x.slug === slug)!;
  const page = FEATURE_PAGES[slug];
  const shown = SHOWN[slug];
  const phone = shown.visual.kind === "drawn" && shown.visual.device === "phone";

  return (
    <section
      id={`feature-${slug}`}
      aria-labelledby={`feature-${slug}-title`}
      className="border-canvas-line scroll-mt-24 border-t py-24 lg:py-32"
    >
      <div className="max-w-page mx-auto grid gap-12 px-4 sm:px-6 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:gap-16 lg:px-10">
        <div className="lg:pt-6">
          <span className="bg-site-accent text-canvas grid size-12 place-items-center rounded-xl">
            <f.icon aria-hidden className="size-5" strokeWidth={1.8} />
          </span>
          <h2
            id={`feature-${slug}-title`}
            className="text-fg mt-6 text-4xl leading-[1.05] font-semibold text-balance sm:text-5xl"
          >
            {f.name}
          </h2>
          <p className="text-fg-soft mt-5 text-base leading-7 sm:text-lg sm:leading-8">{shown.pitch}</p>
          <ul className="mt-7 space-y-3">
            {page.blocks.map((b) => (
              <li key={b.title} className="text-fg flex gap-3 text-sm leading-6">
                <Check aria-hidden className="text-site-accent mt-1 size-4 shrink-0" strokeWidth={2.2} />
                {b.title}
              </li>
            ))}
          </ul>
          <Link
            href={f.href}
            className="text-site-accent hover:text-site-accent-hover mt-8 inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold"
          >
            How {f.name.toLowerCase()} works
            <ArrowUpRight aria-hidden className="size-4" />
          </Link>
        </div>

        <div>
          <div className="flex justify-center">
            <Switch mode={mode} onChange={setMode} controls={panel} />
          </div>
          <div id={panel} className="mt-6">
            {mode === "see" ? (
              <PointerTilt max={4} className={cn(phone && "mx-auto w-full max-w-xs")}>
                <VisualView visual={shown.visual} />
              </PointerTilt>
            ) : (
              <BrowserFrame url="Sample data, nothing is sent">
                <div className="p-3 sm:p-5">
                  <FeatureDemo kind={page.demo.kind} />
                </div>
              </BrowserFrame>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}

export function Showcase() {
  return (
    <>
      {FEATURES.map((f) => (
        <FeatureBand key={f.slug} slug={f.slug} />
      ))}
    </>
  );
}
