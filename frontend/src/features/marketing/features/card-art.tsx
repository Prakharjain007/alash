import {
  ArrowRight,
  Check,
  FileText,
  ReceiptIndianRupee,
  ScanFace,
  Star,
  Trash2,
  TriangleAlert,
} from "lucide-react";

import type { FeatureSlug } from "@/features/marketing/site";
import { cn } from "@/lib/utils";

/**
 * Custom infographics for the four feature cards on /features. Each explains the feature's idea
 * at a glance with sample values (never results). Decorative: the card text says it in words.
 * Photos are plain tiles (CLAUDE.md hard rule 1).
 */

const tile = "bg-canvas-high border-canvas-line rounded-md border";

function FaceArt() {
  const hits = [1, 3, 6];
  return (
    <div className="flex items-center gap-5">
      <div className="flex flex-col items-center gap-2">
        <span className="border-site-accent text-site-accent grid size-20 place-items-center rounded-full border-2 border-dashed">
          <ScanFace className="size-9" strokeWidth={1.4} />
        </span>
        <span className="text-fg-soft text-xs font-medium">Selfie</span>
      </div>
      <ArrowRight className="text-fg-muted size-5 shrink-0" />
      <div className="flex flex-col items-center gap-2">
        <div className="grid grid-cols-4 gap-1.5">
          {Array.from({ length: 8 }, (_, i) => (
            <span
              key={i}
              className={cn(tile, "relative h-12 w-10", hits.includes(i) && "border-site-accent border-2")}
            >
              {hits.includes(i) ? (
                <span className="bg-site-accent text-canvas absolute -top-2 -right-2 grid size-5 place-items-center rounded-full">
                  <Check className="size-3" strokeWidth={3} />
                </span>
              ) : null}
            </span>
          ))}
        </div>
        <span className="flex gap-1.5 text-xs font-medium">
          <span className="bg-site-accent text-canvas rounded-full px-2 py-0.5">3 photos found</span>
          <span className="bg-success-subtle text-success rounded-full px-2 py-0.5">Selfie deleted</span>
        </span>
      </div>
    </div>
  );
}

function SelectionArt() {
  const marks = [
    { icon: Check, tone: "bg-success text-white", label: "Selected" },
    { icon: Star, tone: "bg-info text-white", label: "Important" },
    null,
    { icon: Check, tone: "bg-success text-white", label: "Selected" },
    { icon: Trash2, tone: "bg-danger text-white", label: "Remove" },
    { icon: Check, tone: "bg-success text-white", label: "Selected" },
  ];
  const pct = 78;
  return (
    <div className="flex items-center gap-7">
      <div className="grid grid-cols-3 gap-1.5">
        {marks.map((m, i) => (
          <span key={i} className={cn(tile, "relative h-14 w-11", m?.label === "Remove" && "opacity-50")}>
            {m ? (
              <span
                className={cn("absolute -top-2 -right-2 grid size-5 place-items-center rounded-full", m.tone)}
              >
                <m.icon className="size-3" strokeWidth={2.6} />
              </span>
            ) : null}
          </span>
        ))}
      </div>
      <div className="flex flex-col items-center">
        <div
          className="grid size-28 place-items-center rounded-full"
          style={{
            background: `conic-gradient(var(--color-accent) ${pct}%, var(--color-canvas-line) 0)`,
          }}
        >
          <div className="bg-canvas-raised grid size-[5.6rem] place-items-center rounded-full text-center">
            <span>
              <span className="font-display text-fg block text-2xl leading-7 font-semibold tabular-nums">
                312
              </span>
              <span className="text-fg-muted block text-[0.7rem]">of 400 picks</span>
            </span>
          </div>
        </div>
        <span className="text-fg-soft mt-2 text-xs">Deadline 12 Jan</span>
      </div>
    </div>
  );
}

function QuoteArt() {
  const steps = [
    { label: "Version 1", note: "Draft", tone: "border-canvas-line text-fg-soft" },
    { label: "Version 2", note: "Sent", tone: "border-canvas-line text-fg-soft" },
    { label: "Version 3", note: "Agreed", tone: "border-site-accent text-site-accent border-2" },
  ];
  return (
    <div className="flex w-full max-w-md flex-col gap-4">
      <ol className="flex items-center gap-1.5">
        {steps.map((s, i) => (
          <li key={s.label} className="flex flex-1 items-center gap-1.5">
            <span
              className={cn("bg-canvas-high min-w-0 flex-1 rounded-lg border px-2 py-2 text-center", s.tone)}
            >
              <FileText className="mx-auto size-4" strokeWidth={1.8} />
              <span className="mt-1 block text-xs font-semibold whitespace-nowrap">{s.label}</span>
              <span className="block text-[0.7rem] opacity-80">{s.note}</span>
            </span>
            {i < steps.length - 1 ? <ArrowRight className="text-fg-muted size-3.5 shrink-0" /> : null}
          </li>
        ))}
      </ol>
      <div className="bg-canvas-high border-canvas-line flex items-center gap-3 rounded-lg border px-3 py-2.5">
        <span className="bg-success-subtle text-success grid size-8 place-items-center rounded-md">
          <ReceiptIndianRupee className="size-4" strokeWidth={1.8} />
        </span>
        <span className="flex-1 text-xs">
          <span className="text-fg block font-semibold">GST invoice from version 3</span>
          <span className="text-fg-muted block">18% GST, your numbering</span>
        </span>
        <span className="font-display text-fg text-lg font-semibold tabular-nums">₹4,02,380</span>
      </div>
    </div>
  );
}

function DatesArt() {
  const days = [
    { d: "12", fn: "Haldi", kind: "booked" },
    { d: "13", fn: "Sangeet", kind: "tentative" },
    { d: "14", fn: "Wedding", kind: "clash" },
    { d: "15", fn: "Reception", kind: "booked" },
  ] as const;
  return (
    <div className="w-full max-w-md">
      <div className="grid grid-cols-4 gap-2">
        {days.map((x) => (
          <div key={x.d} className={cn(tile, "p-2")}>
            <span className="text-fg-muted block text-xs tabular-nums">Feb {x.d}</span>
            <span
              className={cn(
                "mt-2 block truncate rounded px-1.5 py-1 text-[0.7rem] font-medium",
                x.kind === "booked" && "bg-site-accent text-canvas",
                x.kind === "tentative" && "border-site-accent text-site-accent border border-dashed",
                x.kind === "clash" && "bg-warning-subtle text-warning border-warning border",
              )}
            >
              {x.fn}
            </span>
          </div>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs">
        <span className="text-fg-soft inline-flex items-center gap-1.5">
          <span className="bg-site-accent size-2.5 rounded-sm" /> Booked
        </span>
        <span className="text-fg-soft inline-flex items-center gap-1.5">
          <span className="border-site-accent size-2.5 rounded-sm border border-dashed" /> Tentative
        </span>
        <span className="text-warning inline-flex items-center gap-1.5 font-medium">
          <TriangleAlert className="size-3.5" strokeWidth={2} /> Crew clash on 14 Feb
        </span>
      </div>
    </div>
  );
}

export const CARD_ART: Record<FeatureSlug, () => React.JSX.Element> = {
  "face-search": FaceArt,
  "photo-selection": SelectionArt,
  quotations: QuoteArt,
  "event-dates": DatesArt,
};
