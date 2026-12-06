"use client";

import { HelpCircle, Plus } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useId, useState } from "react";

import { EASE_OUT } from "@/components/marketing/motion";
import { cn } from "@/lib/utils";

import { billingFaq } from "./faq-content";
import type { FaqItem } from "./faq-list";

/**
 * Questions as separate glass cards. Each is a disclosure button (aria-expanded/aria-controls)
 * inside a heading; the answer grows open in answer to the click and simply appears when the
 * visitor asks for reduced motion. Only one is open at a time: opening a question closes the
 * last one. Pass `open`/`onOpenChange` to share that across several lists on one page.
 */
export function FaqAccordion({
  items,
  headingLevel = 3,
  className,
  open: openProp,
  onOpenChange,
}: {
  items: FaqItem[];
  headingLevel?: 2 | 3 | 4;
  className?: string;
  /** The open question (controlled), or null when all are closed. */
  open?: string | null;
  onOpenChange?: (q: string | null) => void;
}) {
  const [own, setOwn] = useState<string | null>(null);
  const open = openProp === undefined ? own : openProp;
  const setOpen = onOpenChange ?? setOwn;
  const base = useId();
  const reduce = useReducedMotion();
  const Heading = `h${headingLevel}` as const;

  function toggle(q: string) {
    setOpen(open === q ? null : q);
  }

  return (
    <ul className={cn("space-y-3", className)}>
      {items.map((item, i) => {
        const isOpen = open === item.q;
        const Icon = item.icon ?? HelpCircle;
        const buttonId = `${base}-q${i}`;
        const panelId = `${base}-a${i}`;
        return (
          <li
            key={item.q}
            className={cn("glass rounded-2xl transition-colors duration-300", isOpen && "border-site-accent/40")}
          >
            <Heading className="font-sans text-base font-medium">
              <button
                id={buttonId}
                type="button"
                aria-expanded={isOpen}
                aria-controls={isOpen ? panelId : undefined}
                onClick={() => toggle(item.q)}
                className="text-fg flex min-h-16 w-full items-center gap-4 rounded-2xl px-4 py-3 text-left sm:px-5"
              >
                <span
                  aria-hidden
                  className={cn(
                    "border-canvas-line grid size-10 shrink-0 place-items-center rounded-xl border transition-colors duration-300",
                    isOpen ? "bg-site-accent/15 text-site-accent border-site-accent/30" : "bg-canvas-raised text-fg-soft",
                  )}
                >
                  <Icon className="size-5" strokeWidth={1.75} />
                </span>
                <span className="flex-1 text-[0.95rem] leading-6 sm:text-base">{item.q}</span>
                <span
                  aria-hidden
                  className={cn(
                    "grid size-9 shrink-0 place-items-center rounded-full border transition-[background-color,border-color,color] duration-300",
                    isOpen ? "bg-site-accent text-canvas border-site-accent" : "border-canvas-line text-fg-soft",
                  )}
                >
                  <Plus
                    className={cn(
                      "size-4 transition-transform duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] motion-reduce:transition-none",
                      isOpen && "rotate-45",
                    )}
                    strokeWidth={2.25}
                  />
                </span>
              </button>
            </Heading>
            <AnimatePresence initial={false}>
              {isOpen ? (
                <motion.div
                  id={panelId}
                  role="region"
                  aria-labelledby={buttonId}
                  key="answer"
                  initial={reduce ? false : { height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={reduce ? { opacity: 0, transition: { duration: 0 } } : { height: 0, opacity: 0 }}
                  transition={{ duration: 0.4, ease: EASE_OUT }}
                  className="overflow-hidden"
                >
                  <p className="text-fg-soft max-w-prose px-4 pb-5 text-sm leading-7 sm:pr-5 sm:pl-[4.75rem] sm:text-[0.95rem]">
                    {item.a}
                  </p>
                </motion.div>
              ) : null}
            </AnimatePresence>
          </li>
        );
      })}
    </ul>
  );
}

/** The billing questions on the pricing page (built here so icons stay on the client). */
export function BillingFaq({ trialDays }: { trialDays: number | null }) {
  return <FaqAccordion items={billingFaq(trialDays)} />;
}
