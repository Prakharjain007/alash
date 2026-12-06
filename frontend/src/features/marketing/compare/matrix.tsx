"use client";

import { Blocks, Check, Minus, Plus, Sheet, Smartphone } from "lucide-react";
import { GlassCard, GlassIcon } from "@/components/marketing/glass";
import { cn } from "@/lib/utils";

import { COLUMNS, GROUPS, OTHERS_STRONGER, type Cell, type Verdict } from "./data";

/**
 * The comparison, grouped into accordion panels. Studio Slate's column is a tinted strip under an
 * oxblood header. Each panel is a real <table> with a caption and scoped headers; on phones it
 * scrolls sideways with the feature column pinned. Every verdict is a symbol plus a word.
 */

/** The Studio Slate column: a tinted strip with accent edges. */
const SLATE = "bg-site-accent/[0.06] border-site-accent/40 border-x";

function PartlyIcon({ className }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 20 20" className={className}>
      <circle cx="10" cy="10" r="7.25" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <path d="M10 2.75a7.25 7.25 0 0 1 0 14.5z" fill="currentColor" />
    </svg>
  );
}

function VerdictMark({ verdict }: { verdict: Verdict }) {
  if (verdict === "yes")
    return (
      <span className="bg-site-accent text-canvas grid size-5 shrink-0 place-items-center rounded-full">
        <Check aria-hidden className="size-3.5" strokeWidth={3} />
      </span>
    );
  if (verdict === "partial") return <PartlyIcon className="text-fg-soft size-5 shrink-0" />;
  return (
    <span className="border-canvas-line text-fg-muted grid size-5 shrink-0 place-items-center rounded-full border">
      <Minus aria-hidden className="size-3" strokeWidth={2.5} />
    </span>
  );
}

const WORD: Record<Verdict, { label: string; tone: string }> = {
  yes: { label: "Yes", tone: "text-fg font-semibold" },
  partial: { label: "Partly", tone: "text-fg-soft font-medium" },
  no: { label: "No", tone: "text-fg-muted" },
};

function VerdictCell({ cell, slate, last }: { cell: Cell; slate: boolean; last: boolean }) {
  const [verdict, note] = Array.isArray(cell) ? cell : [cell, undefined];
  return (
    <td
      className={cn(
        "px-4 py-3.5 align-top transition-colors",
        slate
          ? cn(SLATE, "group-hover:bg-site-accent/[0.1]", last && "rounded-b-xl border-b")
          : "bg-canvas-high border-canvas-line/70 group-hover:bg-canvas-raised border-b",
      )}
    >
      <span className="flex items-center gap-2 text-sm">
        <VerdictMark verdict={verdict} />
        <span className={WORD[verdict].tone}>{WORD[verdict].label}</span>
      </span>
      {note ? <span className="text-fg-muted mt-1.5 block pl-7 text-xs leading-5">{note}</span> : null}
    </td>
  );
}

function Legend() {
  return (
    <ul aria-label="How to read the table" className="text-fg-soft flex flex-wrap gap-x-6 gap-y-2 text-sm">
      {(["yes", "partial", "no"] as const).map((v) => (
        <li key={v} className="flex items-center gap-2">
          <VerdictMark verdict={v} />
          {v === "partial" ? "Partly, with a note on why" : WORD[v].label}
        </li>
      ))}
    </ul>
  );
}

function GroupTable({ title, rows }: { title: string; rows: (typeof GROUPS)[number]["rows"] }) {
  return (
    <div
      role="region"
      aria-label={`${title}: comparison table`}
      tabIndex={0}
      className="focus-visible:outline-site-accent overflow-x-auto px-2 pb-3 focus-visible:outline-2 sm:px-3"
    >
      <table className="w-full min-w-[44rem] border-separate border-spacing-0 text-left lg:min-w-0">
        <caption className="sr-only">{title}: Studio Slate compared with other kinds of tools</caption>
        <colgroup>
          <col className="w-[11rem] sm:w-[15rem] lg:w-[34%]" />
          <col />
          <col />
          <col />
          <col />
        </colgroup>
        <thead>
          <tr>
            <th
              scope="col"
              className="bg-canvas-high text-fg-muted sticky left-0 z-10 h-12 px-4 text-xs font-medium sm:px-5"
            >
              Feature
            </th>
            {COLUMNS.map((c, i) => (
              <th
                key={c.name}
                scope="col"
                className={cn(
                  "h-12 px-4 align-middle text-xs",
                  i === 0 ? "bg-site-accent text-canvas rounded-t-xl font-semibold" : "text-fg-soft font-medium",
                )}
              >
                <span className="sr-only">{c.name}</span>
                <span aria-hidden>
                  <span className="sm:hidden">{c.short}</span>
                  <span className="hidden sm:inline">{c.name}</span>
                </span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, ri) => (
            <tr key={r.feature} className="group">
              <th
                scope="row"
                className="bg-canvas-high group-hover:bg-canvas-raised border-canvas-line/70 text-fg sticky left-0 z-10 border-b py-3.5 pr-4 pl-4 align-top text-sm leading-6 font-normal transition-colors sm:pl-5"
              >
                {r.feature}
              </th>
              {r.cells.map((cell, i) => (
                <VerdictCell
                  key={COLUMNS[i].name}
                  cell={cell}
                  slate={i === 0}
                  last={ri === rows.length - 1}
                />
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** How many rows Studio Slate covers fully, shown on each closed group. */
function yesCount(rows: (typeof GROUPS)[number]["rows"]) {
  return rows.filter((r) => (Array.isArray(r.cells[0]) ? r.cells[0][0] : r.cells[0]) === "yes").length;
}

/**
 * The comparison as an accordion: one group per panel (native <details>, so it works without
 * script and with the keyboard), the first open. Each panel holds its own small table.
 */
export function ComparisonMatrix() {
  return (
    <div>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <Legend />
        <p className="text-fg-muted text-xs lg:hidden">Swipe a table sideways to see every column.</p>
      </div>
      <div className="space-y-3">
        {GROUPS.map((g, gi) => (
          <details
            key={g.title}
            open={gi === 0}
            name="compare-groups"
            className="glass group/acc acc overflow-hidden rounded-2xl"
          >
            <summary className="hover:bg-fg/[0.03] flex min-h-16 cursor-pointer list-none items-center gap-4 px-5 py-4 sm:px-6 [&::-webkit-details-marker]:hidden">
              <span className="font-display text-fg flex-1 text-2xl font-semibold">{g.title}</span>
              <span className="text-fg-soft hidden text-sm sm:inline">
                Studio Slate: {yesCount(g.rows)} of {g.rows.length} fully
              </span>
              <span className="bg-site-accent text-canvas grid size-8 shrink-0 place-items-center rounded-full transition-transform duration-300 ease-out group-open/acc:rotate-45">
                <Plus aria-hidden className="size-4" strokeWidth={2.4} />
              </span>
            </summary>
            <GroupTable title={g.title} rows={g.rows} />
          </details>
        ))}
      </div>
      <p className="text-fg-muted mt-4 text-xs leading-5">
        Categories describe what is typical for each kind of tool, checked November 2026. Individual products
        vary.
      </p>
    </div>
  );
}

export function OthersStronger() {
  return (
    <div>
      <div className="max-w-2xl">
        <h3 className="font-display text-fg text-3xl leading-tight font-semibold sm:text-4xl">
          Where other tools are stronger
        </h3>
        <p className="text-fg-soft mt-3 text-base leading-7">
          A fair comparison says what we don&apos;t do, so you can choose with the full picture.
        </p>
      </div>
      <ul className="mt-10 grid gap-5 md:grid-cols-3">
        {OTHERS_STRONGER.map((o, i) => (
          <li key={o.who}>
            <GlassCard className="h-full p-6">
              <GlassIcon icon={[Smartphone, Blocks, Sheet][i]} tone="fg" className="size-11 rounded-xl" />
              <h4 className="text-fg mt-5 text-base font-semibold">{o.who}</h4>
              <p className="text-fg-soft mt-2 text-sm leading-6">{o.what}</p>
            </GlassCard>
          </li>
        ))}
      </ul>
    </div>
  );
}
