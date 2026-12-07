import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { TONE_TILE, type Tone } from "./tone";

/**
 * The one thing to do next on a page, said plainly with its action beside it (Cull → Share → Collect
 * payment). A washed card with a tone tile; its action is the page's primary button, so the page
 * header's other actions step down to outline while it shows. Use at most one per page.
 */
export function NextStep({
  icon: Icon,
  tone = "brand",
  title,
  body,
  action,
  label = "Next step",
  className,
}: {
  icon: LucideIcon;
  tone?: Tone;
  title: ReactNode;
  body?: ReactNode;
  action?: ReactNode;
  /** Short context above the title. */
  label?: string;
  className?: string;
}) {
  return (
    <section
      aria-label={label}
      className={cn(
        "bg-hero border-line shadow-card relative flex flex-col gap-4 overflow-hidden rounded-2xl border p-4 sm:flex-row sm:items-center sm:p-5",
        className,
      )}
    >
      <span aria-hidden className="absolute inset-y-0 left-0 w-1 bg-(image:--progress-gradient)" />
      <div className="flex min-w-0 flex-1 items-start gap-3.5">
        <span
          aria-hidden
          className={cn("flex size-11 shrink-0 items-center justify-center rounded-xl", TONE_TILE[tone])}
        >
          <Icon className="size-5" />
        </span>
        <div className="min-w-0">
          <p className="text-champagne-deep text-caption font-semibold">{label}</p>
          <p className="text-ink text-subsection font-semibold text-pretty">{title}</p>
          {body ? <p className="text-ink-soft mt-0.5 text-sm text-pretty">{body}</p> : null}
        </div>
      </div>
      {action ? <div className="flex shrink-0 flex-wrap gap-2 sm:justify-end">{action}</div> : null}
    </section>
  );
}
