import { Check, TriangleAlert } from "lucide-react";

import { PointerTilt } from "@/components/marketing/motion";

import { STAGES, type Stage } from "./data";

/**
 * One wedding, stage by stage. On the left, the usual way: a muted dashed card with the tools it
 * lives in. On the right, the same stage in Studio Slate: an oxblood card that lifts and leans
 * towards the pointer. Nothing moves on scroll, so the text is always sharp.
 */

function StageRow({ stage, index }: { stage: Stage; index: number }) {
  return (
    <li className="relative grid gap-4 md:grid-cols-[12rem_minmax(0,1fr)_minmax(0,1fr)] md:gap-8 lg:gap-12">
      <div className="flex items-baseline gap-3 md:block md:pt-5">
        <span className="bg-site-accent text-canvas relative z-10 inline-grid size-9 place-items-center rounded-full text-sm font-semibold tabular-nums">
          {index + 1}
        </span>
        <h3 className="font-display text-fg text-2xl leading-8 font-semibold md:mt-3">{stage.stage}</h3>
      </div>

      <div className="border-canvas-line bg-canvas-raised/60 rounded-2xl border border-dashed p-5">
        <p className="text-fg-muted mb-3 text-xs font-medium">The usual way</p>
        <ul aria-label="Tools used today" className="flex flex-wrap gap-1.5">
          {stage.tools.map((t) => (
            <li key={t} className="border-canvas-line text-fg-soft rounded-md border px-2 py-0.5 text-xs">
              {t}
            </li>
          ))}
        </ul>
        <p className="text-fg-soft mt-4 flex gap-2.5 text-sm leading-6">
          <TriangleAlert aria-hidden className="text-danger mt-1 size-4 shrink-0" />
          <span>
            <span className="sr-only">What goes wrong: </span>
            {stage.today}
          </span>
        </p>
      </div>

      <PointerTilt className="h-full" max={5}>
        <div className="tone-dark lift h-full rounded-2xl p-5">
          <p className="text-site-accent mb-3 text-xs font-medium">With Studio Slate</p>
          <p className="text-fg flex gap-3 text-sm leading-6">
            <span className="bg-site-accent text-canvas mt-0.5 grid size-5 shrink-0 place-items-center rounded-full">
              <Check aria-hidden className="size-3.5" strokeWidth={3} />
            </span>
            <span>{stage.withSlate}</span>
          </p>
        </div>
      </PointerTilt>
    </li>
  );
}

export function StageComparison() {
  return (
    <ol className="relative space-y-10 md:space-y-14">
      <span
        aria-hidden
        className="bg-canvas-line absolute top-4 bottom-4 left-[1.125rem] hidden w-px md:block"
      />
      {STAGES.map((s, i) => (
        <StageRow key={s.stage} stage={s} index={i} />
      ))}
    </ol>
  );
}
