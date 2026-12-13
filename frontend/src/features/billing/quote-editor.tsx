"use client";

import { ArrowDown, ArrowUp, CalendarDays, Clock, GripVertical, MapPin, Minus, Plus, X } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { ChoiceSelect } from "@/components/shared/choice-select";
import { DatePicker } from "@/components/shared/date-picker";
import { Field } from "@/components/shared/form-layout";
import { SettingSwitch } from "@/components/shared/setting-row";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { QUOTE_ADD_ONS, QUOTE_DELIVERABLES, QUOTE_SERVICES, WEDDING_FUNCTIONS } from "@/lib/choices";
import { formatDate, formatPaise, paiseToRupeesInput, rupeesToPaise } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useRegion } from "@/lib/region";

import {
  useBillingSettings,
  useKeepQuoteDraft,
  useProfiles,
  useSaveQuoteDraft,
  useTermsLibrary,
} from "./api";
import { quoteCost, useServices } from "@/features/packages/api";
import { useCan } from "@/features/auth/me-context";
import { pickedTerms, QuoteTerms } from "./quote-terms";
import { amountToPercent, percentToAmount, quoteProblems, quoteTotals, type TaxMode } from "./quote-totals";
import { layoutFrom, QuoteDesigner, QuotePreview, type QuoteLayout } from "./quote-layout";

// --- the draft the studio edits (rupee strings; converted to paise when saved) -----------------

export type Counted = { key: number; count: number; name: string };
type Program = {
  key: number;
  function_id: string | null;
  name: string;
  event_date: string | null;
  end_date: string | null;
  time_label: string;
  venue: string;
  services: Counted[];
  note: string;
  /** Per-function pricing: this function's price (rupees, as typed), or included in another's. */
  price: string;
  included: boolean;
};
type AddOn = { key: number; name: string; price: string; unit: string; quantity: number; included: boolean };
type Line = { key: number; text: string };
export type Draft = {
  profileId: string;
  title: string;
  bride: string;
  groom: string;
  intro: string;
  programs: Program[];
  /** One price for the event, or a price per function that adds up to the package price. */
  pricing: "package" | "per_function";
  deliverables: Counted[];
  complimentary: Counted[];
  price: string;
  discountMode: "percent" | "amount";
  discountPercent: string;
  discountAmount: string;
  /** Tax rate in percent, as typed: a GST slab in India ("0", "5", "12", "18"), any rate elsewhere. */
  gst: string;
  taxMode: TaxMode;
  addOns: AddOn[];
  notes: Line[];
  validUntil: string | null;
  /** Itemised or total-only prices; null follows the studio's billing setting. */
  priceDisplay: S["BillingSettings"]["quote_price_display"] | null;
  /** Terms picked from the studio's library, in print order; null prints the letterhead's terms. */
  termIds: string[] | null;
  /** Kept as they were: the PDF prints the payment policy and terms from the business profile. */
  policy: Pick<S["QuoteContent"], "payment_terms" | "terms">;
  /** How the PDF prints: section order, headings, style and what shows. */
  layout: QuoteLayout;
};

/** Add-on names used by earlier drafts, so an old draft doesn't list the same add-on twice. */
const ADD_ON_RENAMED: Record<string, string> = {
  "Extra program (photo and video)": "Extra program (photo + video)",
  "Pre-wedding shoot (photos only)": "Pre-wedding (photos only)",
  "Pre-wedding shoot (photos and video)": "Pre-wedding (photos + video)",
  "LED photo gallery (24x36 inch, 10 frames)": "LED photo gallery (24x36 inch)",
  "Live streaming": "4K live camera",
};

/** Sensible unit and quantity for add-ons sold by the piece, filled in only where the row has none. */
const ADD_ON_UNITS: Record<string, { unit: string; quantity: number }> = {
  "Extra album sheets": { unit: "per sheet", quantity: 10 },
  "LED photo gallery (24x36 inch)": { unit: "per frame", quantity: 10 },
};
function addOnDefaults(name: string, row: AddOn): Partial<AddOn> {
  const d = ADD_ON_UNITS[name];
  return d && !row.unit.trim()
    ? { unit: d.unit, quantity: row.quantity > 1 ? row.quantity : d.quantity }
    : {};
}

/** One row per add-on name; where an old draft had both spellings, the one with a price is kept. */
function uniqueAddOns(rows: AddOn[]): AddOn[] {
  const out: AddOn[] = [];
  for (const row of rows) {
    const same = out.findIndex((x) => x.name.trim() && x.name === row.name);
    if (same < 0) out.push(row);
    else if (!(rupeesToPaise(out[same].price) ?? 0) && (rupeesToPaise(row.price) ?? 0)) out[same] = row;
  }
  return out;
}

let nextKey = 1;
export const key = () => nextKey++;

export function fromContent(c: S["QuoteContent"]): Draft {
  return {
    profileId: c.business_profile_id ?? "",
    title: c.title,
    bride: c.bride_name ?? "",
    groom: c.groom_name ?? "",
    intro: c.intro ?? "",
    programs: (c.programs ?? []).map((p) => ({
      key: key(),
      function_id: p.function_id ?? null,
      name: p.name,
      event_date: p.event_date ?? null,
      end_date: p.end_date ?? null,
      time_label: p.time_label ?? "",
      venue: p.venue ?? "",
      services: (p.services ?? []).map((s) => ({ key: key(), count: s.count ?? 1, name: s.name })),
      note: p.note ?? "",
      price: p.price_paise ? paiseToRupeesInput(p.price_paise) : "",
      included: Boolean(p.included),
    })),
    pricing: c.pricing ?? "package",
    deliverables: (c.deliverables ?? []).map((d) => ({ key: key(), count: d.count ?? 1, name: d.name })),
    complimentary: (c.complimentary ?? []).map((d) => ({ key: key(), count: d.count ?? 1, name: d.name })),
    price: paiseToRupeesInput(c.package_price_paise ?? 0),
    discountMode: c.discount_mode ?? "amount",
    discountPercent: c.discount_percent ? String(c.discount_percent) : "",
    discountAmount: c.discount_paise ? paiseToRupeesInput(c.discount_paise) : "",
    gst: String(c.gst_rate ?? 18),
    taxMode: (c.tax_mode ?? "exclusive") as TaxMode,
    addOns: uniqueAddOns(
      (c.add_ons ?? []).map((a) => ({
        key: key(),
        name: ADD_ON_RENAMED[a.name] ?? a.name,
        price: paiseToRupeesInput(a.price_paise ?? 0),
        unit: a.unit ?? "",
        quantity: a.quantity ?? 1,
        included: Boolean(a.included),
      })),
    ),
    notes: (c.notes ?? []).map((text) => ({ key: key(), text })),
    validUntil: c.valid_until ?? null,
    priceDisplay: c.price_display ?? null,
    termIds: c.terms_snippet_ids ?? null,
    policy: { payment_terms: c.payment_terms ?? [], terms: c.terms ?? null },
    layout: layoutFrom(c.layout),
  };
}

const paise = (rupees: string) => rupeesToPaise(rupees) ?? 0;

/** Per-function pricing: the package price is the sum of the functions' prices; the discount
 * keeps whichever side the studio typed. Package pricing leaves the draft as it is. */
export function withFunctionTotal(d: Draft): Draft {
  if (d.pricing !== "per_function") return d;
  const total = d.programs.reduce((sum, p) => sum + (p.included ? 0 : paise(p.price)), 0);
  const price = paiseToRupeesInput(total);
  return d.discountMode === "amount"
    ? { ...d, price, discountPercent: String(amountToPercent(total, paise(d.discountAmount)) || "") }
    : {
        ...d,
        price,
        discountAmount: paiseToRupeesInput(percentToAmount(total, Number(d.discountPercent) || 0)),
      };
}
const blankToNull = (v: string) => v.trim() || null;

/** Moves one row of a list (deliverables, add-ons); a move off either end leaves the list as it is. */
export function moveItem<T>(rows: T[], from: number, to: number): T[] {
  if (from === to || to < 0 || to >= rows.length || from < 0 || from >= rows.length) return rows;
  const list = [...rows];
  const [moved] = list.splice(from, 1);
  list.splice(to, 0, moved);
  return list;
}

/** Removes a program; with per-function prices the total and the discount follow. */
export function removeProgram(d: Draft, programKey: number): Draft {
  return withFunctionTotal({ ...d, programs: d.programs.filter((p) => p.key !== programKey) });
}

/** A percentage to two places, halves rounded up (as the server does). */
export const twoPlaces = (n: number) => Math.round((n + Number.EPSILON) * 100) / 100;

/** Saved form: rows without a name are left out, so a half-typed row never blocks the autosave. */
export function toContent(d: Draft): S["QuoteContent"] {
  const noGst = d.taxMode === "none" || !Number(d.gst);
  return {
    version: 2,
    business_profile_id: d.profileId || null,
    title: d.title.trim().length >= 2 ? d.title.trim() : "Quotation",
    bride_name: blankToNull(d.bride),
    groom_name: blankToNull(d.groom),
    intro: blankToNull(d.intro),
    programs: d.programs
      .filter((p) => p.name.trim())
      .map((p) => ({
        function_id: p.function_id,
        name: p.name.trim(),
        event_date: p.event_date,
        end_date: p.function_id ? null : p.end_date,
        time_label: blankToNull(p.time_label),
        venue: blankToNull(p.venue),
        services: p.services
          .filter((s) => s.name.trim())
          .map((s) => ({ count: s.count, name: s.name.trim() })),
        note: blankToNull(p.note),
        price_paise: p.price.trim() ? paise(p.price) : null,
        included: p.included,
      })),
    pricing: d.pricing,
    deliverables: counted(d.deliverables),
    complimentary: counted(d.complimentary),
    package_price_paise: paise(d.price),
    discount_mode: d.discountMode,
    discount_paise: d.discountMode === "amount" ? paise(d.discountAmount) : 0,
    discount_percent: d.discountMode === "percent" ? twoPlaces(Number(d.discountPercent) || 0) : 0,
    gst_rate: noGst ? 0 : Math.round(Number(d.gst) * 100) / 100,
    tax_mode: noGst ? "none" : d.taxMode,
    add_ons: d.addOns
      .filter((a) => a.name.trim())
      .map((a) => ({
        name: a.name.trim(),
        price_paise: paise(a.price),
        unit: blankToNull(a.unit),
        quantity: a.quantity,
        included: a.included,
      })),
    notes: d.notes.map((n) => n.text.trim()).filter(Boolean),
    ...d.policy,
    terms_snippet_ids: d.termIds,
    valid_until: d.validUntil,
    price_display: d.priceDisplay,
    layout: { ...d.layout, closing_note: d.layout.closing_note?.trim() || null },
  };
}

const counted = (rows: Counted[]) =>
  rows.filter((x) => x.name.trim()).map((x) => ({ count: x.count, name: x.name.trim() }));

/** Problems that stop saving (as opposed to things only needed before sending). */
export function saveError(d: Draft): string | null {
  if (d.price.trim() && rupeesToPaise(d.price) === null) return "Enter the package price, e.g. 170000.";
  const badFn =
    d.pricing === "per_function" &&
    d.programs.find((p) => !p.included && p.price.trim() && rupeesToPaise(p.price) === null);
  if (badFn) return `Enter the price for ${badFn.name || "a function"}, e.g. 60000.`;
  if (d.discountMode === "amount" && d.discountAmount.trim() && rupeesToPaise(d.discountAmount) === null)
    return "Enter the discount as an amount.";
  const pct = Number(d.discountPercent);
  if (d.discountMode === "percent" && d.discountPercent.trim() && (Number.isNaN(pct) || pct < 0 || pct > 100))
    return "The discount percentage must be between 0 and 100.";
  if (d.discountMode === "amount" && paise(d.discountAmount) > paise(d.price))
    return "The discount can't be more than the package price.";
  const rate = Number(d.gst);
  if (d.gst.trim() && (Number.isNaN(rate) || rate < 0 || rate > 30))
    return "The tax rate must be between 0 and 30%.";
  const bad = d.addOns.find((a) => a.price.trim() && rupeesToPaise(a.price) === null);
  if (bad) return `Enter the price of "${bad.name || "the add-on"}" as an amount.`;
  return null;
}

// --- small pieces -------------------------------------------------------------------------------

function Stepper({
  value,
  onChange,
  label,
}: {
  value: number;
  onChange: (n: number) => void;
  label: string;
}) {
  // While typing the box may be empty; the count itself stays 1 to 999.
  const [text, setText] = useState<string | null>(null);
  return (
    <div
      className="border-line-strong flex h-10 shrink-0 items-center rounded-lg border"
      role="group"
      aria-label={label}
    >
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        aria-label={`Fewer: ${label}`}
        disabled={value <= 1}
        onClick={() => {
          setText(null);
          onChange(Math.max(1, value - 1));
        }}
      >
        <Minus className="size-3.5" aria-hidden />
      </Button>
      <input
        aria-label={label}
        inputMode="numeric"
        className="text-ink focus-visible:ring-burgundy h-8 w-9 rounded-md bg-transparent text-center text-sm tabular-nums outline-none focus-visible:ring-2"
        value={text ?? String(value)}
        onFocus={(e) => e.currentTarget.select()}
        onChange={(e) => {
          const digits = e.target.value.replace(/\D/g, "").slice(0, 3);
          setText(digits);
          const n = Number(digits);
          if (n >= 1) onChange(Math.min(999, n));
        }}
        onBlur={() => setText(null)}
      />
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        aria-label={`More: ${label}`}
        disabled={value >= 999}
        onClick={() => {
          setText(null);
          onChange(Math.min(999, value + 1));
        }}
      >
        <Plus className="size-3.5" aria-hidden />
      </Button>
    </div>
  );
}

function Block({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) {
  return (
    <section
      className="bg-surface border-line shadow-card space-y-4 rounded-2xl border p-5"
      aria-label={title}
    >
      <div>
        <h3 className="text-subsection font-semibold">{title}</h3>
        {hint ? <p className="text-ink-soft text-caption mt-0.5">{hint}</p> : null}
      </div>
      {children}
    </section>
  );
}

function TextLines({
  label,
  lines,
  onChange,
  placeholder,
  addLabel,
}: {
  label: string;
  lines: Line[];
  onChange: (lines: Line[]) => void;
  placeholder: string;
  addLabel: string;
}) {
  // A line added from the keyboard takes the focus, so a list can be typed without the mouse.
  const [focusKey, setFocusKey] = useState<number | null>(null);
  const addAfter = (i: number) => {
    const line = { key: key(), text: "" };
    setFocusKey(line.key);
    onChange([...lines.slice(0, i + 1), line, ...lines.slice(i + 1)]);
  };
  return (
    <div className="space-y-2">
      {lines.map((line, i) => (
        <div key={line.key} className="flex gap-2">
          <Input
            aria-label={`${label} ${i + 1}`}
            placeholder={placeholder}
            value={line.text}
            autoFocus={line.key === focusKey}
            enterKeyHint="next"
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.nativeEvent.isComposing) {
                e.preventDefault();
                addAfter(i);
              }
            }}
            onChange={(e) =>
              onChange(lines.map((l) => (l.key === line.key ? { ...l, text: e.target.value } : l)))
            }
          />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label={`Remove ${label.toLowerCase()} ${i + 1}`}
            onClick={() => onChange(lines.filter((l) => l.key !== line.key))}
          >
            <X className="size-4" aria-hidden />
          </Button>
        </div>
      ))}
      <Button type="button" variant="outline" size="sm" onClick={() => addAfter(lines.length - 1)}>
        <Plus className="size-4" aria-hidden /> {addLabel}
      </Button>
    </div>
  );
}

// --- the maker ----------------------------------------------------------------------------------

type SaveState =
  { kind: "saved"; at: Date } | { kind: "saving" } | { kind: "pending" } | { kind: "error"; message: string };

/** A reorderable list of counted items (deliverables, complimentary items): drag, arrows, +/- and remove. */
export function CountedList({
  rows,
  onChange,
  listLabel,
  itemLabel,
  noun,
  addLabel,
  options = QUOTE_DELIVERABLES,
}: {
  rows: Counted[];
  onChange: (rows: Counted[]) => void;
  listLabel: string;
  itemLabel: string;
  noun: string;
  addLabel: string;
  options?: readonly string[];
}) {
  const dragFrom = useRef<number | null>(null);
  const move = (from: number, to: number) => onChange(moveItem(rows, from, to));
  return (
    <>
      <ul className="space-y-2" aria-label={listLabel}>
        {rows.map((d, i) => (
          <li
            key={d.key}
            draggable
            onDragStart={() => (dragFrom.current = i)}
            onDragOver={(e) => e.preventDefault()}
            onDrop={() => {
              const from = dragFrom.current;
              dragFrom.current = null;
              if (from !== null && from !== i) move(from, i);
            }}
            className="border-line bg-surface flex flex-wrap items-start gap-2 rounded-lg border p-2"
          >
            <GripVertical className="text-ink-muted mt-2.5 size-4 cursor-grab" aria-hidden />
            <Stepper
              label={`${d.name || noun} count`}
              value={d.count}
              onChange={(count) => onChange(rows.map((x) => (x.key === d.key ? { ...x, count } : x)))}
            />
            <div className="min-w-48 flex-1">
              <label htmlFor={`qm-cl${d.key}`} className="sr-only">
                {itemLabel} {i + 1}
              </label>
              <ChoiceSelect
                id={`qm-cl${d.key}`}
                value={d.name}
                onChange={(name) => onChange(rows.map((x) => (x.key === d.key ? { ...x, name } : x)))}
                options={options}
                placeholder={`Choose a ${noun}`}
                otherLabel="Something else…"
                otherPlaceholder="e.g. Teaser (approx. 1 min)"
              />
            </div>
            <div className="flex">
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={`Move ${d.name || noun} up`}
                disabled={i === 0}
                onClick={() => move(i, i - 1)}
              >
                <ArrowUp className="size-4" aria-hidden />
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={`Move ${d.name || noun} down`}
                disabled={i === rows.length - 1}
                onClick={() => move(i, i + 1)}
              >
                <ArrowDown className="size-4" aria-hidden />
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={`Remove ${d.name || noun}`}
                onClick={() => onChange(rows.filter((x) => x.key !== d.key))}
              >
                <X className="size-4" aria-hidden />
              </Button>
            </div>
          </li>
        ))}
      </ul>
      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={() => onChange([...rows, { key: key(), count: 1, name: "" }])}
      >
        <Plus className="size-4" aria-hidden /> {addLabel}
      </Button>
    </>
  );
}

/**
 * The quotation maker, in a large window. Everything saves as a draft by itself a moment after a
 * change, and again on closing, so leaving midway loses nothing. Notes print only in the PDF, and
 * the payment policy and terms and conditions come from the business profile (Settings, Billing).
 */
export function QuoteMaker({
  quotation,
  open,
  onOpenChange,
  onSend,
}: {
  quotation: S["QuotationOut"];
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Saves, closes the maker and opens the share window. */
  onSend?: () => void;
}) {
  const { symbol, gst } = useRegion();
  const taxWord = gst ? "GST" : "tax";
  // mutateAsync is stable; the mutation object itself changes every render.
  const { mutateAsync: saveDraft } = useSaveQuoteDraft(quotation.id);
  const { mutateAsync: keepDraft, isPending: keeping } = useKeepQuoteDraft(quotation.id);
  const [naming, setNaming] = useState(false);
  const [versionName, setVersionName] = useState("");
  // Content: what's quoted. Design: how the PDF looks, with the real PDF beside it.
  const [view, setView] = useState<"content" | "design">("content");
  // The live PDF sits beside the form on wide screens; on phones and tablets it would push the form away.
  const [livePreview, setLivePreview] = useState(
    () => typeof window === "undefined" || window.matchMedia("(min-width: 1024px)").matches,
  );
  const [draft, setDraft] = useState<Draft>(() => fromContent(quotation.content!));
  const lastSaved = useRef(JSON.stringify(toContent(draft)));
  const [state, setState] = useState<SaveState>({ kind: "saved", at: new Date(quotation.updated_at) });
  const set = <K extends keyof Draft>(k: K, v: Draft[K]) => setDraft((d) => ({ ...d, [k]: v }));
  const draftRef = useRef(draft);
  useEffect(() => {
    draftRef.current = draft;
  }, [draft]);
  // Saves run one at a time, each with the newest draft, so an older save can never land last.
  const queue = useRef<Promise<boolean>>(Promise.resolve(true));
  const setProgram = (pk: number, patch: Partial<Program>) =>
    setDraft((d) =>
      withFunctionTotal({ ...d, programs: d.programs.map((p) => (p.key === pk ? { ...p, ...patch } : p)) }),
    );

  const blocked = saveError(draft);
  const flush = useCallback((): Promise<boolean> => {
    const run = queue.current.then(async () => {
      const d = draftRef.current;
      if (saveError(d)) return false;
      const content = toContent(d);
      const json = JSON.stringify(content);
      if (json === lastSaved.current) return true;
      setState({ kind: "saving" });
      try {
        await saveDraft(content);
        lastSaved.current = json;
        // Typing during the save leaves changes still to save; the autosave picks them up.
        const newer = JSON.stringify(toContent(draftRef.current)) !== json;
        setState(newer ? { kind: "pending" } : { kind: "saved", at: new Date() });
        return true;
      } catch (e) {
        setState({ kind: "error", message: e instanceof ApiError ? e.message : "Couldn't save the draft." });
        return false;
      }
    });
    queue.current = run.catch(() => false);
    return run;
  }, [saveDraft]);

  // Autosave a moment after the studio stops typing.
  useEffect(() => {
    if (!open || blocked) return;
    if (JSON.stringify(toContent(draft)) === lastSaved.current) return;
    setState((s) => (s.kind === "pending" ? s : { kind: "pending" }));
    const timer = setTimeout(() => void flush(), 1200);
    return () => clearTimeout(timer);
  }, [draft, open, blocked, flush]);

  /** Closing always works: it saves what it can, and says so when the last change couldn't be. */
  async function close() {
    if (blocked) {
      onOpenChange(false);
      toast.error(`Closed. The last change wasn't saved: ${blocked}`);
      return;
    }
    const ok = await flush();
    onOpenChange(false);
    if (ok) toast.success("Quotation draft saved");
    else toast.error("Closed, but the last change couldn't be saved. Open the maker to try again.");
  }

  const price = paise(draft.price);
  const discount =
    draft.discountMode === "percent"
      ? percentToAmount(price, Number(draft.discountPercent) || 0)
      : paise(draft.discountAmount);
  const amount = (a: AddOn) => paise(a.price) * a.quantity;
  const chosenAddOns = draft.addOns.filter((a) => a.included && a.name.trim());
  const optionalAddOns = draft.addOns.filter((a) => !a.included && a.name.trim());
  const chosen = chosenAddOns.reduce((sum, a) => sum + amount(a), 0);
  const noGst = draft.taxMode === "none" || !Number(draft.gst);
  const totals = quoteTotals({
    packagePaise: price,
    discountPaise: Math.min(discount, price),
    addOnsPaise: chosen,
    gstRate: noGst ? 0 : Number(draft.gst),
    taxMode: noGst ? "none" : draft.taxMode,
  });
  const content = useMemo(() => toContent(draft), [draft]);
  const problems = quoteProblems({
    programs: (content.programs ?? []).map((p) => ({ services: p.services ?? [] })),
    packagePaise: price,
  });
  const can = useCan();
  const priceList = useServices(open);
  const listed = (kind: S["ServiceOut"]["kind"], base: readonly string[]) => [
    ...new Set([...(priceList.data ?? []).filter((x) => x.kind === kind).map((x) => x.name), ...base]),
  ];
  const usualPrice = (name: string) =>
    priceList.data?.find((x) => x.name.toLowerCase() === name.trim().toLowerCase())?.price_paise ?? null;
  // What it costs the studio (from the price list): only people who see money, never printed.
  const cost = can("finance.read") ? quoteCost(content, priceList.data) : null;
  const profiles = useProfiles();
  const defaultProfile = profiles.data?.find((x) => x.is_default) ?? profiles.data?.[0];
  const profile = profiles.data?.find((x) => x.id === draft.profileId) ?? defaultProfile;
  const library = useTermsLibrary(open);
  const studioDisplay = useBillingSettings().data?.quote_price_display ?? "itemised";
  const noTerms =
    draft.termIds === null
      ? profiles.data && !profile?.quote_terms?.trim()
      : library.data && pickedTerms(draft.termIds, library.data).length === 0;
  // Not required to send, but easy to miss: the PDF prints these only when they exist.
  const checks = [
    (content.deliverables ?? []).length === 0 ? "No deliverables listed yet" : null,
    profiles.data && !profile?.quote_payment_terms?.trim() ? "No payment policy on this letterhead" : null,
    noTerms
      ? draft.termIds === null
        ? "No terms and conditions on this letterhead"
        : "No terms and conditions picked"
      : null,
  ].filter((x): x is string => Boolean(x));

  return (
    <Dialog open={open} onOpenChange={(o) => (o ? onOpenChange(true) : void close())}>
      <DialogContent
        className="flex h-[min(92dvh,60rem)] flex-col gap-0 p-0 sm:max-w-6xl"
        showCloseButton={false}
      >
        <DialogHeader className="border-line flex-row flex-wrap items-center justify-between gap-3 border-b px-6 py-4">
          <div className="min-w-0">
            <DialogTitle>Quotation maker</DialogTitle>
            <DialogDescription>
              {quotation.number ? `${quotation.number}, version` : "Version"} {quotation.current_version}, a
              draft for {quotation.client_name}. It saves by itself.
            </DialogDescription>
          </div>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <span className="text-ink text-sm whitespace-nowrap">
              <span className="text-ink-soft">Total </span>
              <span className="font-semibold tabular-nums">{formatPaise(totals.totalPaise)}</span>
            </span>
            <span
              className={cn("text-caption", state.kind === "error" ? "text-danger" : "text-ink-soft")}
              role="status"
            >
              {state.kind === "saving"
                ? "Saving…"
                : state.kind === "pending"
                  ? "Unsaved changes"
                  : state.kind === "error"
                    ? state.message
                    : `Saved ${state.at.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}`}
            </span>
            {state.kind === "error" && !blocked ? (
              <Button type="button" variant="ghost" size="sm" onClick={() => void flush()}>
                Try again
              </Button>
            ) : null}
            {naming ? (
              <form
                className="flex items-center gap-2"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!(await flush())) return;
                  try {
                    const next = await keepDraft(versionName.trim() || null);
                    toast.success(
                      `Version ${quotation.current_version} kept. You're now editing version ${next.current_version}.`,
                    );
                  } catch (err) {
                    showError(err, "Couldn't keep this version.");
                  }
                }}
              >
                <Input
                  aria-label="Name this version"
                  placeholder="e.g. Before discount"
                  className="w-56"
                  maxLength={300}
                  autoFocus
                  value={versionName}
                  onChange={(e) => setVersionName(e.target.value)}
                />
                <Button type="submit" variant="outline" disabled={keeping || Boolean(blocked)}>
                  {keeping ? "Keeping…" : "Keep version"}
                </Button>
                <Button type="button" variant="ghost" onClick={() => setNaming(false)}>
                  Cancel
                </Button>
              </form>
            ) : (
              <Button
                type="button"
                variant="outline"
                disabled={Boolean(blocked)}
                onClick={() => setNaming(true)}
              >
                Save as new version
              </Button>
            )}
            <Button type="button" variant="outline" onClick={() => void close()}>
              Save and close
            </Button>
            {onSend ? (
              <Button
                type="button"
                disabled={Boolean(blocked) || problems.length > 0}
                title={problems.length > 0 ? `Before sending: ${problems.join(", ")}` : undefined}
                onClick={async () => {
                  if (await flush()) onSend();
                  else toast.error("Couldn't save the draft, so it wasn't sent.");
                }}
              >
                Send to client
              </Button>
            ) : null}
          </div>
        </DialogHeader>

        <div className="border-line flex items-center justify-between gap-3 border-b px-6 py-2">
          <Tabs value={view} onValueChange={(v) => setView(v as "content" | "design")}>
            <TabsList aria-label="Quotation maker view">
              <TabsTrigger value="content">Content</TabsTrigger>
              <TabsTrigger value="design">Design</TabsTrigger>
            </TabsList>
          </Tabs>
          <div className="flex items-center gap-3">
            <p className="text-ink-soft text-caption hidden md:block">
              {view === "content"
                ? "What you're quoting: programs, price, add-ons and terms."
                : "How the PDF looks. The preview is the real PDF and updates as you type."}
            </p>
            {view === "content" ? (
              <div className="flex items-center gap-2">
                <Label htmlFor="qm-live" className="text-ink text-sm">
                  Live preview
                </Label>
                <Switch id="qm-live" checked={livePreview} onCheckedChange={setLivePreview} />
              </div>
            ) : null}
          </div>
        </div>

        {view === "design" ? (
          <div className="grid min-h-0 flex-1 overflow-y-auto lg:grid-cols-[minmax(0,26rem)_minmax(0,1fr)] lg:overflow-hidden">
            <div className="p-4 sm:p-6 lg:overflow-y-auto">
              <QuoteDesigner layout={draft.layout} onChange={(v) => set("layout", v)} />
            </div>
            <div className="border-line bg-paper flex min-h-0 flex-col border-t p-4 sm:p-6 lg:border-t-0 lg:border-l">
              <QuotePreview
                quotationId={quotation.id}
                content={content}
                paused={blocked}
                className="flex-1"
              />
            </div>
          </div>
        ) : null}

        <div
          className={cn(
            "grid min-h-0 flex-1 overflow-y-auto",
            livePreview
              ? "lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:overflow-hidden"
              : "lg:grid-cols-[minmax(0,1fr)_20rem]",
            view === "design" && "hidden",
          )}
        >
          {/* With the live preview on, the form and the preview scroll on their own, so the PDF stays in view. */}
          <div className={cn("space-y-4 p-4 sm:p-6", livePreview && "lg:overflow-y-auto")}>
            {blocked ? (
              <p
                role="alert"
                className="border-danger/30 bg-danger-subtle text-danger rounded-lg border px-3 py-2 text-sm"
              >
                {blocked}
              </p>
            ) : null}

            <Block
              title="Who it's for"
              hint={`Client: ${quotation.client_name}. The bride's and groom's names print on the PDF.`}
            >
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Title" htmlFor="qm-title">
                  <Input id="qm-title" value={draft.title} onChange={(e) => set("title", e.target.value)} />
                </Field>
                <Field
                  label="Letterhead"
                  htmlFor="qm-letterhead"
                  hint="The business name, GSTIN, bank details, payment policy and T&C printed on the PDF."
                >
                  <NativeSelect
                    id="qm-letterhead"
                    value={draft.profileId}
                    onChange={(e) => set("profileId", e.target.value)}
                  >
                    <option value="">
                      {defaultProfile ? `${defaultProfile.name} (default)` : "Your studio (default)"}
                    </option>
                    {(profiles.data ?? [])
                      .filter((x) => x.id !== defaultProfile?.id)
                      .map((x) => (
                        <option key={x.id} value={x.id}>
                          {x.name}
                        </option>
                      ))}
                  </NativeSelect>
                </Field>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Bride" htmlFor="qm-bride">
                  <Input id="qm-bride" value={draft.bride} onChange={(e) => set("bride", e.target.value)} />
                </Field>
                <Field label="Groom" htmlFor="qm-groom">
                  <Input id="qm-groom" value={draft.groom} onChange={(e) => set("groom", e.target.value)} />
                </Field>
              </div>
              <Field label="Note to the family" htmlFor="qm-intro" hint="Optional. A line or two at the top.">
                <Textarea
                  id="qm-intro"
                  rows={2}
                  value={draft.intro}
                  onChange={(e) => set("intro", e.target.value)}
                />
              </Field>
            </Block>

            <Block
              title="Programs covered"
              hint={
                draft.pricing === "per_function"
                  ? "Each function, what's included and its price. The total adds up below."
                  : "Each function and what's included. There's one price for the whole event, set below."
              }
            >
              <SettingSwitch
                label="Price each function separately"
                help="Give every function its own price, or mark later days Included. The quotation, invoice and message list them by date."
                checked={draft.pricing === "per_function"}
                onChange={(on) =>
                  setDraft((d) => withFunctionTotal({ ...d, pricing: on ? "per_function" : "package" }))
                }
              />
              {draft.programs.map((p, pi) => (
                <div
                  key={p.key}
                  className="border-line space-y-3 rounded-xl border p-4"
                  aria-label={`Program ${pi + 1}`}
                  role="group"
                >
                  <div className="flex flex-wrap items-end gap-3">
                    <Field label="Function" htmlFor={`qm-p${p.key}`} className="min-w-48 flex-1">
                      <ChoiceSelect
                        id={`qm-p${p.key}`}
                        value={p.name}
                        onChange={(v) => setProgram(p.key, { name: v })}
                        options={WEDDING_FUNCTIONS}
                        placeholder="Choose a function"
                        otherLabel="Custom name…"
                        otherPlaceholder="e.g. Mayra"
                      />
                    </Field>
                    {p.function_id ? null : (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="text-danger"
                        onClick={() => setDraft((d) => removeProgram(d, p.key))}
                      >
                        Remove program
                      </Button>
                    )}
                  </div>
                  {p.function_id ? (
                    <div className="space-y-1.5">
                      <div
                        className={cn(
                          "flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border px-3 py-2.5",
                          p.event_date
                            ? "border-line bg-champagne-subtle"
                            : "border-warning/30 bg-warning-subtle",
                        )}
                      >
                        <span className="flex items-center gap-2">
                          <CalendarDays
                            className={cn("size-5", p.event_date ? "text-burgundy" : "text-warning")}
                            aria-hidden
                          />
                          {p.event_date ? (
                            <span className="text-ink text-base font-semibold tabular-nums">
                              {new Date(`${p.event_date}T00:00:00`).toLocaleDateString("en-IN", {
                                weekday: "short",
                              })}
                              , {formatDate(p.event_date)}
                            </span>
                          ) : (
                            <span className="text-warning text-base font-semibold">Date to be decided</span>
                          )}
                        </span>
                        {p.time_label ? (
                          <span className="text-ink flex items-center gap-1.5 text-sm">
                            <Clock className="text-ink-muted size-4" aria-hidden />
                            {p.time_label}
                          </span>
                        ) : null}
                        {p.venue ? (
                          <span className="text-ink flex min-w-0 items-center gap-1.5 text-sm">
                            <MapPin className="text-ink-muted size-4 shrink-0" aria-hidden />
                            <span className="truncate">{p.venue}</span>
                          </span>
                        ) : null}
                      </div>
                      <p className="text-ink-muted text-caption">
                        From the booking: change the date or venue there and this follows.
                      </p>
                    </div>
                  ) : (
                    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                      <Field label="Date" htmlFor={`qm-d${p.key}`}>
                        <DatePicker
                          id={`qm-d${p.key}`}
                          value={p.event_date}
                          placeholder="To be decided"
                          onChange={(v) => setProgram(p.key, { event_date: v || null })}
                        />
                      </Field>
                      <Field label="Until (if more days)" htmlFor={`qm-e${p.key}`}>
                        <DatePicker
                          id={`qm-e${p.key}`}
                          value={p.end_date}
                          placeholder="One day"
                          onChange={(v) => setProgram(p.key, { end_date: v || null })}
                        />
                      </Field>
                      <Field label="Time" htmlFor={`qm-t${p.key}`}>
                        <Input
                          id={`qm-t${p.key}`}
                          placeholder="e.g. from 10:00"
                          value={p.time_label}
                          onChange={(e) => setProgram(p.key, { time_label: e.target.value })}
                        />
                      </Field>
                      <Field label="Venue" htmlFor={`qm-v${p.key}`}>
                        <Input
                          id={`qm-v${p.key}`}
                          value={p.venue}
                          onChange={(e) => setProgram(p.key, { venue: e.target.value })}
                        />
                      </Field>
                    </div>
                  )}
                  <div className="space-y-2">
                    <p className="text-ink text-sm font-medium">Included</p>
                    {p.services.map((s, si) => (
                      <div key={s.key} className="flex flex-wrap items-start gap-2">
                        <Stepper
                          label={`${s.name || "item"} count`}
                          value={s.count}
                          onChange={(count) =>
                            setProgram(p.key, {
                              services: p.services.map((x) => (x.key === s.key ? { ...x, count } : x)),
                            })
                          }
                        />
                        <div className="min-w-48 flex-1">
                          <label htmlFor={`qm-s${s.key}`} className="sr-only">
                            {p.name || "Program"} item {si + 1}
                          </label>
                          <ChoiceSelect
                            id={`qm-s${s.key}`}
                            value={s.name}
                            onChange={(name) =>
                              setProgram(p.key, {
                                services: p.services.map((x) => (x.key === s.key ? { ...x, name } : x)),
                              })
                            }
                            options={listed("service", QUOTE_SERVICES)}
                            placeholder="Choose what's included"
                            otherLabel="Something else…"
                          />
                        </div>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          aria-label={`Remove ${s.name || "item"}`}
                          onClick={() =>
                            setProgram(p.key, { services: p.services.filter((x) => x.key !== s.key) })
                          }
                        >
                          <X className="size-4" aria-hidden />
                        </Button>
                      </div>
                    ))}
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        setProgram(p.key, { services: [...p.services, { key: key(), count: 1, name: "" }] })
                      }
                    >
                      <Plus className="size-4" aria-hidden /> Add to {p.name || "this program"}
                    </Button>
                  </div>
                  {draft.pricing === "per_function" ? (
                    <div className="flex flex-wrap items-end gap-4">
                      <Field label={`Price (${symbol})`} htmlFor={`qm-pp${p.key}`} className="w-44">
                        <Input
                          id={`qm-pp${p.key}`}
                          inputMode="decimal"
                          placeholder="e.g. 60000"
                          value={p.included ? "" : p.price}
                          disabled={p.included}
                          aria-invalid={Boolean(p.price.trim()) && rupeesToPaise(p.price) === null}
                          onChange={(e) => setProgram(p.key, { price: e.target.value })}
                        />
                      </Field>
                      <label className="text-ink flex h-10 items-center gap-2 text-sm">
                        <Checkbox
                          checked={p.included}
                          onCheckedChange={(v) => setProgram(p.key, { included: v === true })}
                        />
                        Included (no separate price)
                      </label>
                    </div>
                  ) : null}
                  <Field label="Note" htmlFor={`qm-n${p.key}`} hint="Optional, e.g. Coverage till Vidaai.">
                    <Input
                      id={`qm-n${p.key}`}
                      value={p.note}
                      onChange={(e) => setProgram(p.key, { note: e.target.value })}
                    />
                  </Field>
                </div>
              ))}
              <Button
                type="button"
                variant="outline"
                onClick={() =>
                  set("programs", [
                    ...draft.programs,
                    {
                      key: key(),
                      function_id: null,
                      name: "",
                      event_date: null,
                      end_date: null,
                      time_label: "",
                      venue: "",
                      services: [{ key: key(), count: 1, name: "" }],
                      note: "",
                      price: "",
                      included: false,
                    },
                  ])
                }
              >
                <Plus className="size-4" aria-hidden /> Add program
              </Button>
            </Block>

            <Block title="Deliverables" hint="What the family receives. Drag to reorder, or use the arrows.">
              <CountedList
                rows={draft.deliverables}
                onChange={(v) => set("deliverables", v)}
                listLabel="Deliverables"
                itemLabel="Deliverable"
                noun="deliverable"
                addLabel="Add deliverable"
                options={listed("deliverable", QUOTE_DELIVERABLES)}
              />
            </Block>

            <Block
              title="Complimentary"
              hint="Given free with the package, printed in their own list under the deliverables."
            >
              <CountedList
                rows={draft.complimentary}
                onChange={(v) => set("complimentary", v)}
                listLabel="Complimentary items"
                itemLabel="Complimentary item"
                noun="complimentary item"
                addLabel="Add complimentary item"
                options={listed("deliverable", QUOTE_DELIVERABLES)}
              />
            </Block>

            <Block
              title="Price"
              hint="One price for the whole event. Type the discount as a percentage or in rupees; the other follows."
            >
              <div className="grid gap-4 sm:grid-cols-3">
                <Field
                  label={
                    draft.pricing === "per_function"
                      ? `Functions total (${symbol})`
                      : `Package price (${symbol})`
                  }
                  htmlFor="qm-price"
                >
                  <Input
                    id="qm-price"
                    inputMode="decimal"
                    placeholder="e.g. 170000"
                    value={draft.price}
                    readOnly={draft.pricing === "per_function"}
                    title={draft.pricing === "per_function" ? "The sum of the functions' prices" : undefined}
                    onChange={(e) => {
                      const v = e.target.value;
                      setDraft((d) =>
                        d.discountMode === "amount"
                          ? {
                              ...d,
                              price: v,
                              discountPercent: String(
                                amountToPercent(paise(v), paise(d.discountAmount)) || "",
                              ),
                            }
                          : {
                              ...d,
                              price: v,
                              discountAmount: paiseToRupeesInput(
                                percentToAmount(paise(v), Number(d.discountPercent) || 0),
                              ),
                            },
                      );
                    }}
                  />
                </Field>
                <Field label="Discount (%)" htmlFor="qm-dpct">
                  <Input
                    id="qm-dpct"
                    inputMode="decimal"
                    placeholder="e.g. 10"
                    value={draft.discountPercent}
                    onChange={(e) => {
                      const v = e.target.value;
                      setDraft((d) => ({
                        ...d,
                        discountMode: "percent",
                        discountPercent: v,
                        discountAmount: v.trim()
                          ? paiseToRupeesInput(percentToAmount(paise(d.price), Number(v) || 0))
                          : "",
                      }));
                    }}
                  />
                </Field>
                <Field label={`Discount (${symbol})`} htmlFor="qm-damt">
                  <Input
                    id="qm-damt"
                    inputMode="decimal"
                    placeholder="e.g. 25000"
                    value={draft.discountAmount}
                    onChange={(e) => {
                      const v = e.target.value;
                      setDraft((d) => ({
                        ...d,
                        discountMode: "amount",
                        discountAmount: v,
                        discountPercent: v.trim() ? String(amountToPercent(paise(d.price), paise(v))) : "",
                      }));
                    }}
                  />
                </Field>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                {gst ? (
                  <Field label="GST" htmlFor="qm-gst">
                    <NativeSelect id="qm-gst" value={draft.gst} onChange={(e) => set("gst", e.target.value)}>
                      <option value="0">No GST</option>
                      <option value="5">5%</option>
                      <option value="12">12%</option>
                      <option value="18">18%</option>
                    </NativeSelect>
                  </Field>
                ) : (
                  <Field label="Sales tax (%)" htmlFor="qm-gst" hint="0 for no tax.">
                    <Input
                      id="qm-gst"
                      type="number"
                      inputMode="decimal"
                      min={0}
                      max={30}
                      step={0.01}
                      className="tabular-nums"
                      value={draft.gst}
                      onChange={(e) => set("gst", e.target.value)}
                    />
                  </Field>
                )}
                <Field label="The price is" htmlFor="qm-mode">
                  <NativeSelect
                    id="qm-mode"
                    value={draft.taxMode}
                    disabled={!Number(draft.gst)}
                    onChange={(e) => set("taxMode", e.target.value as TaxMode)}
                  >
                    <option value="exclusive">Before {taxWord}</option>
                    <option value="inclusive">Including {taxWord}</option>
                    <option value="none">No {taxWord} charged</option>
                  </NativeSelect>
                </Field>
              </div>
            </Block>

            <Block
              title="Add-ons"
              hint="Priced separately, as price x quantity. They're listed as optional unless you tick “Family chose it”, which adds them to the total and the invoice."
            >
              {draft.addOns.length > 0 ? (
                <div className="space-y-2">
                  <div
                    aria-hidden
                    className="text-caption text-ink-soft hidden gap-2 px-3 sm:grid sm:grid-cols-[minmax(0,1fr)_7rem_7rem_6.5rem_8.5rem_7.5rem]"
                  >
                    <span>Add-on</span>
                    <span>Price ({symbol})</span>
                    <span>Per</span>
                    <span>Quantity</span>
                    <span>In the total</span>
                    <span />
                  </div>
                  <ul className="space-y-2" aria-label="Add-ons in this quotation">
                    {draft.addOns.map((a, i) => {
                      const patch = (p: Partial<AddOn>) =>
                        setDraft((d) => ({
                          ...d,
                          addOns: d.addOns.map((x) => (x.key === a.key ? { ...x, ...p } : x)),
                        }));
                      const move = (to: number) =>
                        setDraft((d) => ({ ...d, addOns: moveItem(d.addOns, i, to) }));
                      const taken = new Set(draft.addOns.filter((x) => x.key !== a.key).map((x) => x.name));
                      const name = a.name || "Add-on";
                      return (
                        <li
                          key={a.key}
                          className="border-line grid gap-2 rounded-lg border p-3 sm:grid-cols-[minmax(0,1fr)_7rem_7rem_6.5rem_8.5rem_7.5rem] sm:items-start"
                        >
                          <div className="min-w-0">
                            <label htmlFor={`qm-ao${a.key}`} className="sr-only">
                              Add-on {i + 1}
                            </label>
                            <ChoiceSelect
                              id={`qm-ao${a.key}`}
                              value={a.name}
                              onChange={(next) => {
                                const usual = usualPrice(next);
                                patch({
                                  name: next,
                                  ...addOnDefaults(next, a),
                                  ...(usual !== null && !a.price.trim()
                                    ? { price: paiseToRupeesInput(usual) }
                                    : {}),
                                });
                              }}
                              options={listed("add_on", QUOTE_ADD_ONS).filter((o) => !taken.has(o))}
                              placeholder="Choose an add-on"
                              otherLabel="Something else…"
                              otherPlaceholder="e.g. Haldi highlights reel"
                            />
                          </div>
                          <Input
                            aria-label={`${name} price in rupees`}
                            inputMode="decimal"
                            placeholder="e.g. 10000"
                            value={a.price}
                            onChange={(e) => patch({ price: e.target.value })}
                          />
                          <Input
                            aria-label={`${name} per`}
                            placeholder="e.g. per sheet"
                            value={a.unit}
                            onChange={(e) => patch({ unit: e.target.value })}
                          />
                          <Stepper
                            label={`${name} quantity`}
                            value={a.quantity}
                            onChange={(quantity) => patch({ quantity })}
                          />
                          <label className="text-ink-soft flex h-10 items-center gap-2 text-sm whitespace-nowrap">
                            <Checkbox
                              checked={a.included}
                              onCheckedChange={(v) => patch({ included: Boolean(v) })}
                            />
                            Family chose it
                          </label>
                          <div className="flex">
                            <Button
                              type="button"
                              variant="ghost"
                              size="icon"
                              aria-label={`Move ${name} up`}
                              disabled={i === 0}
                              onClick={() => move(i - 1)}
                            >
                              <ArrowUp className="size-4" aria-hidden />
                            </Button>
                            <Button
                              type="button"
                              variant="ghost"
                              size="icon"
                              aria-label={`Move ${name} down`}
                              disabled={i === draft.addOns.length - 1}
                              onClick={() => move(i + 1)}
                            >
                              <ArrowDown className="size-4" aria-hidden />
                            </Button>
                            <Button
                              type="button"
                              variant="ghost"
                              size="icon"
                              aria-label={`Remove ${a.name || "add-on"}`}
                              onClick={() =>
                                setDraft((d) => ({ ...d, addOns: d.addOns.filter((x) => x.key !== a.key) }))
                              }
                            >
                              <X className="size-4" aria-hidden />
                            </Button>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              ) : null}
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() =>
                  set("addOns", [
                    ...draft.addOns,
                    { key: key(), name: "", price: "", unit: "", quantity: 1, included: false },
                  ])
                }
              >
                <Plus className="size-4" aria-hidden /> Add add-on
              </Button>
            </Block>

            <Block title="Notes" hint="Printed only in the PDF, after the price.">
              <TextLines
                label="Note"
                lines={draft.notes}
                onChange={(v) => set("notes", v)}
                placeholder="e.g. Transport, stay and location charges are not included"
                addLabel="Add note"
              />
              <p className="text-ink-soft text-sm">
                The payment policy prints from your{" "}
                <Link href="/settings/billing" className="text-ink hover:text-burgundy font-medium underline">
                  billing profile
                </Link>
                .
              </p>
              <Field
                label="Valid until"
                htmlFor="qm-valid"
                hint={
                  profile
                    ? `Optional. New quotations start ${profile.quote_valid_days} days ahead.`
                    : "Optional."
                }
              >
                <DatePicker
                  id="qm-valid"
                  value={draft.validUntil}
                  placeholder="No end date"
                  onChange={(v) => set("validUntil", v || null)}
                />
              </Field>
              <Field
                label="Show prices"
                htmlFor="qm-price-display"
                hint="Total only shows the family one figure on the PDF, the web quote and the WhatsApp message, and the invoice gets one line."
              >
                <NativeSelect
                  id="qm-price-display"
                  value={draft.priceDisplay ?? ""}
                  onChange={(e) =>
                    set(
                      "priceDisplay",
                      (e.target.value || null) as S["BillingSettings"]["quote_price_display"] | null,
                    )
                  }
                >
                  <option value="">
                    Studio default ({studioDisplay === "total_only" ? "total only" : "itemised"})
                  </option>
                  <option value="itemised">Itemised, every price line by line</option>
                  <option value="total_only">Total only</option>
                </NativeSelect>
              </Field>
            </Block>

            <Block title="Terms" hint="Printed in the PDF under Terms and conditions, in this order.">
              <QuoteTerms
                ids={draft.termIds}
                library={library.data}
                letterheadTerms={profile?.quote_terms}
                onChange={(v) => set("termIds", v)}
              />
            </Block>
          </div>

          <aside
            className={cn(
              "border-line bg-paper space-y-4 border-t p-4 sm:p-6 lg:border-t-0 lg:border-l",
              livePreview ? "lg:overflow-y-auto" : "lg:sticky lg:top-0 lg:self-start",
            )}
          >
            {livePreview && view === "content" ? (
              <QuotePreview
                quotationId={quotation.id}
                content={content}
                paused={blocked}
                className="h-[70dvh] lg:h-[calc(100%-1rem)] lg:min-h-[28rem]"
              />
            ) : null}
            <div>
              <p className="text-ink-soft text-sm">Total</p>
              <p className="font-display text-ink text-4xl leading-tight font-semibold tabular-nums">
                {formatPaise(totals.totalPaise)}
              </p>
              <p className="text-ink-muted text-caption">
                {noGst
                  ? `No ${taxWord} charged`
                  : draft.taxMode === "inclusive"
                    ? `Includes ${taxWord} ${draft.gst}%`
                    : `Including ${taxWord} ${draft.gst}%`}
              </p>
            </div>
            <dl className="space-y-1.5 text-sm">
              <div className="flex justify-between gap-3">
                <dt className="text-ink-soft">Package price</dt>
                <dd className="tabular-nums">{formatPaise(price)}</dd>
              </div>
              {discount ? (
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-soft">
                    Discount ({amountToPercent(price, Math.min(discount, price))}%)
                  </dt>
                  <dd className="tabular-nums">−{formatPaise(Math.min(discount, price))}</dd>
                </div>
              ) : null}
              {chosenAddOns.map((a) => (
                <div key={a.key} className="flex justify-between gap-3">
                  <dt className="text-ink-soft min-w-0">
                    {a.name}
                    {a.quantity > 1 ? (
                      <span className="text-ink-muted text-caption block">
                        {a.quantity} x {formatPaise(paise(a.price))}
                        {a.unit ? ` ${a.unit}` : ""}
                      </span>
                    ) : null}
                  </dt>
                  <dd className="tabular-nums">{formatPaise(amount(a))}</dd>
                </div>
              ))}
              {!noGst ? (
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-soft">{gst ? "GST" : "Tax"}</dt>
                  <dd className="tabular-nums">{formatPaise(totals.gstPaise)}</dd>
                </div>
              ) : null}
            </dl>
            {cost ? (
              <div className="border-line bg-surface rounded-lg border p-3 text-sm">
                <div className="flex justify-between gap-3">
                  <span className="text-ink-soft">Your cost</span>
                  <span className="tabular-nums">{formatPaise(cost.costPaise)}</span>
                </div>
                <div className="flex justify-between gap-3">
                  <span className="text-ink-soft">Your margin</span>
                  <span
                    className={cn(
                      "font-medium tabular-nums",
                      totals.totalPaise - totals.gstPaise - cost.costPaise < 0 ? "text-danger" : "text-ink",
                    )}
                  >
                    {formatPaise(totals.totalPaise - totals.gstPaise - cost.costPaise)}
                    {totals.totalPaise - totals.gstPaise > 0
                      ? ` (${Math.round(((totals.totalPaise - totals.gstPaise - cost.costPaise) * 100) / (totals.totalPaise - totals.gstPaise))}%)`
                      : ""}
                  </span>
                </div>
                <p className="text-ink-muted text-caption mt-1">
                  From {cost.matched} {cost.matched === 1 ? "item" : "items"} on your{" "}
                  <Link href="/settings/services" className="text-ink underline">
                    price list
                  </Link>
                  , before {taxWord}. Only you see this; it never prints.
                </p>
              </div>
            ) : null}
            {optionalAddOns.length > 0 ? (
              <div className="border-line border-t pt-4">
                <p className="text-ink text-sm font-medium">Optional add-ons</p>
                <p className="text-ink-muted text-caption">Listed in the PDF, not in the total.</p>
                <dl className="mt-2 space-y-1.5 text-sm">
                  {optionalAddOns.map((a) => (
                    <div key={a.key} className="flex justify-between gap-3">
                      <dt className="text-ink-soft min-w-0">
                        {a.name}
                        {a.quantity > 1 || a.unit ? (
                          <span className="text-ink-muted text-caption block">
                            {a.quantity > 1 ? `${a.quantity} x ` : ""}
                            {formatPaise(paise(a.price))}
                            {a.unit ? ` ${a.unit}` : ""}
                          </span>
                        ) : null}
                      </dt>
                      <dd className="tabular-nums">{formatPaise(amount(a))}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            ) : null}
            <div className="border-line border-t pt-4">
              <p className="text-ink text-sm font-medium">Before sending</p>
              {problems.length === 0 ? (
                <p className="mt-1 flex items-center gap-2 text-sm">
                  <Badge variant="success">Ready to send</Badge>
                </p>
              ) : (
                <ul className="text-ink-soft mt-1 list-disc space-y-0.5 pl-5 text-sm">
                  {problems.map((p) => (
                    <li key={p}>{p}</li>
                  ))}
                </ul>
              )}
              {checks.length > 0 ? (
                <div className="mt-3 space-y-1">
                  <p className="text-ink-soft text-sm">Also check</p>
                  <ul className="text-warning list-disc space-y-0.5 pl-5 text-sm">
                    {checks.map((c) => (
                      <li key={c}>{c}</li>
                    ))}
                  </ul>
                  {checks.some((c) => c.includes("letterhead")) ? (
                    <Link
                      href="/settings/billing"
                      className="text-ink hover:text-burgundy text-sm font-medium underline"
                    >
                      Add them in billing settings
                    </Link>
                  ) : null}
                </div>
              ) : null}
            </div>
            <Button
              type="button"
              variant="outline"
              className={cn("w-full")}
              disabled={Boolean(blocked)}
              onClick={async () => {
                if (await flush()) window.open(quotation.versions[0]?.download_url, "_blank", "noopener");
              }}
            >
              Preview PDF
            </Button>
          </aside>
        </div>
      </DialogContent>
    </Dialog>
  );
}
