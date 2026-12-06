import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { PointerTilt } from "@/components/marketing/motion";
import { cn } from "@/lib/utils";

/** Shared pieces for the audience pages (/for-studios, /for-guests). */

/** A row with copy on one side and a product visual on the other, alternating by index. */
export function AudienceRow({
  index,
  icon: Icon,
  who,
  title,
  body,
  points,
  visual,
  narrowVisual = false,
}: {
  index: number;
  icon: LucideIcon;
  who: string;
  title: string;
  body: string;
  points: string[];
  visual: ReactNode;
  narrowVisual?: boolean;
}) {
  return (
    <section
      aria-labelledby={`row-${index}`}
      className="border-canvas-line grid items-center gap-10 border-t pt-16 first:border-t-0 first:pt-0 lg:grid-cols-2 lg:gap-16 lg:pt-20"
    >
      <div className={cn("max-w-xl", index % 2 === 1 && "lg:order-2")}>
        <p className="text-site-accent flex items-center gap-2 text-sm font-semibold">
          <span className="bg-site-accent text-canvas grid size-8 place-items-center rounded-lg">
            <Icon aria-hidden className="size-4" strokeWidth={1.8} />
          </span>
          {who}
        </p>
        <h2 id={`row-${index}`} className="text-fg mt-5 text-4xl leading-[1.05] font-semibold text-balance">
          {title}
        </h2>
        <p className="text-fg-soft mt-4 text-base leading-7 sm:text-lg sm:leading-8">{body}</p>
        <ul className="mt-6 space-y-3">
          {points.map((p) => (
            <li key={p} className="text-fg flex gap-3 text-sm leading-6">
              <span aria-hidden className="bg-site-accent mt-2 size-1.5 shrink-0 rounded-full" />
              {p}
            </li>
          ))}
        </ul>
      </div>
      <PointerTilt
        max={4}
        className={cn(index % 2 === 1 && "lg:order-1", narrowVisual && "mx-auto w-full max-w-xs")}
      >
        {visual}
      </PointerTilt>
    </section>
  );
}

const TONE = {
  success: "bg-success-subtle text-success",
  info: "bg-info-subtle text-info",
  warning: "bg-warning-subtle text-warning",
  accent: "bg-site-accent text-canvas",
} as const;

/** A benefit tile with a coloured icon chip (colour marks the kind of gain; the title says it). */
export function BenefitTile({
  icon: Icon,
  tone,
  title,
  body,
}: {
  icon: LucideIcon;
  tone: keyof typeof TONE;
  title: string;
  body: string;
}) {
  return (
    <li className="glass lift rounded-2xl p-6 sm:p-7">
      <span className={cn("grid size-12 place-items-center rounded-xl", TONE[tone])}>
        <Icon aria-hidden className="size-5" strokeWidth={1.8} />
      </span>
      <h3 className="text-fg text-subsection mt-6 font-semibold">{title}</h3>
      <p className="text-fg-soft mt-1.5 text-sm leading-6">{body}</p>
    </li>
  );
}

/** Numbered steps on a line (a real sequence), on a dark or light band. */
export function StepLine({ steps }: { steps: { icon: LucideIcon; title: string; body: string }[] }) {
  return (
    <ol className="relative grid gap-8 md:grid-cols-3 lg:grid-cols-5 lg:gap-5">
      <span
        aria-hidden
        className="bg-canvas-line absolute top-7 right-[10%] left-[10%] hidden h-px lg:block"
      />
      {steps.map((s, i) => (
        <li key={s.title} className="relative flex gap-4 lg:block lg:text-center">
          <span className="bg-site-accent text-canvas relative grid size-14 shrink-0 place-items-center rounded-2xl lg:mx-auto">
            <s.icon aria-hidden className="size-6" strokeWidth={1.7} />
            <span className="bg-canvas text-fg border-canvas-line absolute -top-2 -right-2 grid size-6 place-items-center rounded-full border text-xs font-semibold tabular-nums">
              {i + 1}
            </span>
          </span>
          <span className="lg:mt-5 lg:block">
            <span className="text-fg block text-base font-semibold">{s.title}</span>
            <span className="text-fg-soft mt-1 block text-sm leading-6">{s.body}</span>
          </span>
        </li>
      ))}
    </ol>
  );
}
