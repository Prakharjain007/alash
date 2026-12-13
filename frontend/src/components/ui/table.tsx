"use client"

import * as React from "react"
import { cn } from "@/lib/utils"

type Layout = "full" | "compact" | "cards"

/**
 * Picks the densest layout that still fits: the full table, then a compact one (tighter padding,
 * smaller text), and only when even that overflows, one card per row with the column headers as
 * labels. It measures real overflow, so a wide table turns into cards sooner than a narrow one, and it
 * remembers the width each layout needed so it can step back up when there's room again.
 */
function useFittingLayout(enabled: boolean) {
  const box = React.useRef<HTMLDivElement>(null)
  const [layout, setLayout] = React.useState<Layout>("full")
  const needs = React.useRef<Record<Layout, number>>({ full: 0, compact: 0, cards: 0 })

  React.useLayoutEffect(() => {
    const el = box.current
    if (!enabled || !el) return
    const table = el.querySelector("table")
    if (!table) return
    const fit = () => {
      const width = el.clientWidth
      setLayout((current) => {
        if (current !== "cards" && table.scrollWidth > width + 1) {
          needs.current[current] = table.scrollWidth
          return current === "full" ? "compact" : "cards"
        }
        if (current === "cards" && width >= needs.current.compact) return "compact"
        if (current === "compact" && width >= needs.current.full) return "full"
        return current
      })
    }
    const observer = new ResizeObserver(fit)
    observer.observe(el)
    observer.observe(table)
    return () => observer.disconnect()
  }, [enabled, layout])

  // Card labels come from the column headers, kept in step as rows change.
  React.useLayoutEffect(() => {
    const el = box.current
    if (!enabled || !el) return
    const label = () => {
      // The last column of buttons ("Actions"), or a header only screen readers hear, gets no visible label.
      const cells = [...el.querySelectorAll("thead th")]
      const heads = cells.map((th, i) => {
        const text = th.textContent?.trim() ?? ""
        const buttons = i === cells.length - 1 && /^(actions?|options|menu)$/i.test(text)
        return buttons || !(th as HTMLElement).innerText.trim() ? "" : text
      })
      el.querySelectorAll("tbody tr").forEach((tr) => {
        let column = 0
        for (const cell of tr.children) {
          if (cell instanceof HTMLTableCellElement) {
            if (cell.dataset.label === undefined || cell.dataset.labelAuto !== undefined) {
              cell.dataset.label = cell.colSpan > 1 ? "" : (heads[column] ?? "")
              cell.dataset.labelAuto = ""
            }
            column += cell.colSpan
          }
        }
      })
    }
    label()
    const watcher = new MutationObserver(label)
    watcher.observe(el, { childList: true, subtree: true })
    return () => watcher.disconnect()
  }, [enabled])

  return { box, layout: enabled ? layout : "full" }
}

function Table({
  className,
  stack = true,
  ...props
}: React.ComponentProps<"table"> & {
  /** Turn rows into cards when even the compact table doesn't fit. Off for grids that must stay tables. */
  stack?: boolean
}) {
  const { box, layout } = useFittingLayout(stack)
  return (
    <div
      ref={box}
      data-slot="table-container"
      data-layout={layout}
      className="relative w-full overflow-x-auto"
    >
      <table
        data-slot="table"
        className={cn("w-full caption-bottom text-sm", className)}
        {...props}
      />
    </div>
  )
}

function TableHeader({ className, ...props }: React.ComponentProps<"thead">) {
  return (
    <thead
      data-slot="table-header"
      className={cn("[&_tr]:border-b [&_tr]:border-line-strong [&_tr]:bg-surface-sunken [&_tr]:hover:bg-surface-sunken [&_th]:font-semibold", className)}
      {...props}
    />
  )
}

function TableBody({ className, ...props }: React.ComponentProps<"tbody">) {
  return (
    <tbody
      data-slot="table-body"
      className={cn("[&_tr:last-child]:border-0", className)}
      {...props}
    />
  )
}

function TableFooter({ className, ...props }: React.ComponentProps<"tfoot">) {
  return (
    <tfoot
      data-slot="table-footer"
      className={cn(
        "border-t bg-muted/50 font-medium [&>tr]:last:border-b-0",
        className
      )}
      {...props}
    />
  )
}

function TableRow({ className, ...props }: React.ComponentProps<"tr">) {
  return (
    <tr
      data-slot="table-row"
      className={cn(
        "border-b border-line bg-surface transition-colors hover:bg-champagne-subtle focus-within:bg-champagne-subtle has-aria-expanded:bg-muted/50 data-[state=selected]:bg-muted",
        className
      )}
      {...props}
    />
  )
}

function TableHead({ className, ...props }: React.ComponentProps<"th">) {
  return (
    <th
      data-slot="table-head"
      className={cn(
        "h-10 px-3 text-left align-middle text-sm font-medium whitespace-nowrap text-ink-soft first:pl-5 last:pr-5 [&:has([role=checkbox])]:pr-0",
        className
      )}
      {...props}
    />
  )
}

function TableCell({ className, ...props }: React.ComponentProps<"td">) {
  return (
    <td
      data-slot="table-cell"
      className={cn(
        "px-3 py-3 align-middle whitespace-nowrap first:pl-5 last:pr-5 [&:has([role=checkbox])]:pr-0",
        className
      )}
      {...props}
    />
  )
}

function TableCaption({
  className,
  ...props
}: React.ComponentProps<"caption">) {
  return (
    <caption
      data-slot="table-caption"
      className={cn("mt-4 text-sm text-muted-foreground", className)}
      {...props}
    />
  )
}

export {
  Table,
  TableHeader,
  TableBody,
  TableFooter,
  TableHead,
  TableRow,
  TableCell,
  TableCaption,
}
