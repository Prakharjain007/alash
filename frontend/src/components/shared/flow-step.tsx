import { Check, ChevronDown } from "lucide-react";
import type { ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export type StepState = "done" | "next" | "waiting";

/**
 * One step of a sequence that opens and closes in place (an accordion item). Collapsed, it shows its
 * number (a tick once done), title and a one-line summary of where it stands, so the whole flow reads
 * at a glance; open, the step's controls sit on the ivory tray below the header.
 */
export function FlowStep({
  id,
  number,
  title,
  summary,
  state,
  open,
  onToggle,
  children,
}: {
  /** Used for the heading id; the section is labelled by it. */
  id: string;
  number: number;
  title: string;
  summary: ReactNode;
  state: StepState;
  open: boolean;
  onToggle: () => void;
  children: ReactNode;
}) {
  return (
    <section
      aria-labelledby={id}
      className={cn(
        "bg-surface shadow-card rounded-2xl border transition-[border-color,box-shadow] duration-200",
        state === "next" ? "border-rani/30 ring-rani/10 ring-4" : "border-line",
      )}
    >
      <h3>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={`${id}-body`}
          aria-labelledby={id}
          aria-describedby={`${id}-summary`}
          onClick={onToggle}
          className="focus-visible:ring-burgundy flex w-full items-center gap-4 rounded-2xl px-5 py-4 text-left outline-none focus-visible:ring-2 sm:px-6"
        >
          <span
            aria-hidden
            className={cn(
              "flex size-9 shrink-0 items-center justify-center rounded-full text-sm font-semibold tabular-nums",
              state === "done" && "bg-success text-paper",
              state === "next" && "bg-primary text-paper shadow-cta",
              state === "waiting" && "bg-surface-sunken text-ink-soft",
            )}
          >
            {state === "done" ? <Check className="size-4" /> : number}
          </span>
          <span className="min-w-0 flex-1">
            <span id={id} className="text-ink text-subsection block font-semibold">
              {title}
            </span>
            <span id={`${id}-summary`} className="text-ink-soft block text-sm">
              {summary}
            </span>
          </span>
          {state === "next" && !open ? (
            <Badge variant="brand" className="hidden sm:inline-flex">
              Next step
            </Badge>
          ) : null}
          <ChevronDown
            aria-hidden
            className={cn("text-ink-muted size-5 shrink-0 transition-transform", open && "rotate-180")}
          />
        </button>
      </h3>
      {open ? (
        <div id={`${id}-body`} className="border-line bg-paper space-y-4 rounded-b-2xl border-t p-4 sm:p-6">
          {children}
        </div>
      ) : null}
    </section>
  );
}
