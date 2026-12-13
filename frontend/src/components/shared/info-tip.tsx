"use client";

import { Info } from "lucide-react";
import type { ReactNode } from "react";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

/**
 * A small "i" beside a label that explains a term on hover or focus (and on tap, on phones). Use it for
 * words a studio might read differently (balance due vs overdue), not to repeat the label.
 */
export function InfoTip({
  children,
  label = "What this means",
  className,
}: {
  children: ReactNode;
  label?: string;
  className?: string;
}) {
  return (
    <Tooltip>
      <TooltipTrigger
        aria-label={label}
        className={cn(
          "text-ink-muted hover:text-burgundy focus-visible:ring-ring/50 inline-flex size-5 shrink-0 cursor-help items-center justify-center rounded-full align-middle outline-none focus-visible:ring-2",
          className,
        )}
      >
        <Info className="size-3.5" aria-hidden />
      </TooltipTrigger>
      <TooltipContent className="max-w-64">{children}</TooltipContent>
    </Tooltip>
  );
}
