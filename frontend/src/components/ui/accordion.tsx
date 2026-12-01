"use client";

import { Accordion as AccordionPrimitive } from "@base-ui/react/accordion";
import { ChevronDown, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** Groups that open in place, inside one card. One open at a time unless `multiple`. */
function Accordion({ className, ...props }: AccordionPrimitive.Root.Props) {
  return (
    <AccordionPrimitive.Root
      data-slot="accordion"
      className={cn("bg-surface border-line shadow-card divide-line divide-y rounded-2xl border", className)}
      {...props}
    />
  );
}

function AccordionItem({ className, ...props }: AccordionPrimitive.Item.Props) {
  return <AccordionPrimitive.Item data-slot="accordion-item" className={cn(className)} {...props} />;
}

/** The group's title, with an optional one-line summary of its current settings under it. */
function AccordionTrigger({
  title,
  summary,
  icon: Icon,
  className,
  ...props
}: Omit<AccordionPrimitive.Trigger.Props, "children"> & {
  title: string;
  summary?: ReactNode;
  /** A small icon tile before the title, for settings lists. */
  icon?: LucideIcon;
}) {
  return (
    <AccordionPrimitive.Header data-slot="accordion-header">
      <AccordionPrimitive.Trigger
        data-slot="accordion-trigger"
        className={cn(
          "group/trigger focus-visible:ring-burgundy hover:bg-surface-sunken/40 flex w-full items-center gap-3 px-5 py-3.5 text-left outline-none focus-visible:ring-2 focus-visible:ring-inset sm:px-6",
          className,
        )}
        {...props}
      >
        {Icon ? (
          <span
            aria-hidden
            className="bg-champagne-subtle text-burgundy flex size-9 shrink-0 items-center justify-center rounded-lg"
          >
            <Icon className="size-4.5" />
          </span>
        ) : null}
        <span className="min-w-0 flex-1">
          <span className="text-ink block text-sm font-semibold">{title}</span>
          {summary ? <span className="text-ink-soft text-caption block">{summary}</span> : null}
        </span>
        <ChevronDown
          aria-hidden
          className="text-ink-muted size-4 shrink-0 transition-transform group-data-panel-open/trigger:rotate-180"
        />
      </AccordionPrimitive.Trigger>
    </AccordionPrimitive.Header>
  );
}

function AccordionPanel({ className, children, ...props }: AccordionPrimitive.Panel.Props) {
  return (
    <AccordionPrimitive.Panel data-slot="accordion-panel" {...props}>
      <div className={cn("space-y-4 px-5 pt-1 pb-5 sm:px-6", className)}>{children}</div>
    </AccordionPrimitive.Panel>
  );
}

export { Accordion, AccordionItem, AccordionPanel, AccordionTrigger };
