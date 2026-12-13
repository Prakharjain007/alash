"use client";

import { Check, Copy } from "lucide-react";
import { useEffect, useRef, useState, type ComponentProps, type ReactNode } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** Copies text and reports success for 2 seconds; one place for the clipboard and its failure. */
export function useCopy(timeout = 2000) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  async function copy(text: string): Promise<boolean> {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      toast.error("Couldn't copy. Select the text and copy it yourself.");
      return false;
    }
    setCopied(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setCopied(false), timeout);
    return true;
  }
  return { copied, copy };
}

/**
 * The copy icon turns into a tick (and the label into "Copied") for two seconds after a copy. Two icons
 * sit on top of each other and swap with a scale and fade, so the button never changes size.
 */
export function CopyMorphIcon({ copied, icon }: { copied: boolean; icon?: ReactNode }) {
  return (
    <span className="relative inline-flex size-4 shrink-0 items-center justify-center" aria-hidden>
      <span
        className={cn(
          "absolute inset-0 inline-flex items-center justify-center transition-[opacity,scale] duration-200 ease-(--ease-out-soft)",
          copied ? "scale-50 opacity-0" : "scale-100 opacity-100",
        )}
      >
        {icon ?? <Copy className="size-4" />}
      </span>
      <span
        className={cn(
          "text-success absolute inset-0 inline-flex items-center justify-center transition-[opacity,scale] duration-200 ease-(--ease-out-soft) in-data-[variant=default]:text-current",
          copied ? "scale-100 opacity-100" : "scale-50 opacity-0",
        )}
      >
        <Check className="size-4" strokeWidth={2.5} />
      </span>
    </span>
  );
}

type CopyButtonProps = Omit<ComponentProps<typeof Button>, "onClick" | "children"> & {
  /** The text to copy, or a function that builds it at click time. */
  text: string | (() => string);
  /** Visible label; leave out for an icon-only button (then give `aria-label`). */
  children?: ReactNode;
  copiedLabel?: string;
  /** Icon shown before copying; a copy icon by default. */
  icon?: ReactNode;
  /** Optional toast after copying, for places where the next step needs explaining. */
  toastMessage?: string;
  onCopied?: () => void;
};

export function CopyButton({
  text,
  children,
  copiedLabel = "Copied",
  icon,
  toastMessage,
  onCopied,
  className,
  ...props
}: CopyButtonProps) {
  const { copied, copy } = useCopy();
  return (
    <>
      <Button
        type="button"
        data-copied={copied || undefined}
        className={cn(copied && "border-success/40", className)}
        onClick={async () => {
          if (await copy(typeof text === "function" ? text() : text)) {
            if (toastMessage) toast.success(toastMessage);
            onCopied?.();
          }
        }}
        {...props}
      >
        <CopyMorphIcon copied={copied} icon={icon} />
        {children !== undefined ? (
          <span className="grid">
            {/* Both labels share one cell so the width stays put while they swap. */}
            <span className={cn("col-start-1 row-start-1 transition-opacity", copied && "opacity-0")}>
              {children}
            </span>
            <span
              className={cn("col-start-1 row-start-1 transition-opacity", !copied && "opacity-0")}
              aria-hidden
            >
              {copiedLabel}
            </span>
          </span>
        ) : null}
      </Button>
      {/* Outside the button so its accessible name stays the same while copied. */}
      <span role="status" className="sr-only">
        {copied ? copiedLabel : ""}
      </span>
    </>
  );
}
