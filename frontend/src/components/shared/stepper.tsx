"use client";

import { Check } from "lucide-react";

import { cn } from "@/lib/utils";

/**
 * Numbered steps joined by a line: done steps show a tick and a filled line to the next, the current
 * step wears the CTA gradient, later steps are outlined. Every step is a button named by its label, so
 * a person (or a test) can jump back to any step.
 */
export function Stepper({
  steps,
  current,
  onSelect,
  disabled,
  label = "Steps",
  className,
}: {
  steps: readonly string[];
  current: number;
  onSelect?: (index: number) => void;
  disabled?: boolean;
  label?: string;
  className?: string;
}) {
  return (
    <nav
      aria-label={label}
      className={cn("border-line bg-surface shadow-card rounded-2xl border px-3 py-4 sm:px-5", className)}
    >
      <ol className="flex items-start">
        {steps.map((name, index) => {
          const done = index < current;
          const active = index === current;
          return (
            <li key={name} className="relative flex min-w-0 flex-1 flex-col items-center">
              {index > 0 ? (
                // The line from the previous step: filled once that step is done.
                <span
                  aria-hidden
                  className="bg-line absolute top-4 right-1/2 -left-1/2 h-0.5 -translate-y-1/2 overflow-hidden rounded-full sm:top-[1.125rem]"
                >
                  <span
                    className={cn(
                      "block h-full w-full origin-left bg-(image:--progress-gradient) transition-transform duration-500 ease-(--ease-out-soft)",
                      index <= current ? "scale-x-100" : "scale-x-0",
                    )}
                  />
                </span>
              ) : null}
              <button
                type="button"
                aria-current={active ? "step" : undefined}
                disabled={disabled}
                onClick={() => onSelect?.(index)}
                className="group/step focus-visible:ring-ring/50 relative z-10 flex min-w-0 flex-col items-center gap-1.5 rounded-lg px-1 outline-none focus-visible:ring-3 disabled:cursor-not-allowed"
              >
                <span
                  aria-hidden
                  className={cn(
                    "flex size-8 items-center justify-center rounded-full border-2 text-sm font-semibold tabular-nums transition-[background-color,border-color,color,box-shadow] duration-200 sm:size-9",
                    active &&
                      "bg-primary text-primary-foreground shadow-cta ring-rani/20 border-transparent ring-4",
                    done && "bg-rani-subtle border-rani text-rani-deep group-hover/step:bg-surface",
                    !active &&
                      !done &&
                      "border-line-strong bg-surface text-ink-muted group-hover/step:border-burgundy/60",
                  )}
                >
                  {done ? <Check className="size-4" strokeWidth={3} /> : index + 1}
                </span>
                <span
                  className={cn(
                    "max-w-full truncate text-xs sm:text-sm",
                    active ? "text-ink font-semibold" : done ? "text-ink-soft font-medium" : "text-ink-muted",
                  )}
                >
                  {name}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
