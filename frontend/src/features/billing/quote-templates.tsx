"use client";

import { useQuery } from "@tanstack/react-query";
import { RotateCcw } from "lucide-react";
import Image from "next/image";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";

import { Field } from "@/components/shared/form-layout";
import { FileDrop } from "@/components/shared/file-drop";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

export type Design = S["DocumentDesign"];
type Template = S["DocumentTemplate"];
type Group = Template["group"];

/** The palette's starting colour when a design has none: document content, not an app colour. */
const DEFAULT_BRAND = "#713f49";

const GROUPS: { value: Group | "all"; label: string }[] = [
  { value: "all", label: "All" },
  { value: "wedding", label: "Wedding" },
  { value: "modern", label: "Modern" },
  { value: "minimal", label: "Minimal" },
  { value: "formal", label: "Formal" },
];

export const LAYOUTS: { value: NonNullable<Design["layout"]>; label: string; hint: string }[] = [
  {
    value: "desk",
    label: "Letterhead",
    hint: "Studio name and quote details side by side, then the sections.",
  },
  { value: "crest", label: "Crest", hint: "A centred crest with the couple's names; takes a cover photo." },
  { value: "cover", label: "Cover page", hint: "A full first page with a photo, then the quote." },
  { value: "band", label: "Colour band", hint: "A solid band of colour across the top." },
  { value: "margin", label: "Side margin", hint: "Section titles in a left column, content on the right." },
  { value: "letter", label: "Letter", hint: "Opens with a greeting, like a letter to the family." },
  { value: "summary", label: "Summary first", hint: "The total and key facts up front, details after." },
  { value: "compact", label: "One page", hint: "Tight spacing so most quotes fit on one page." },
  {
    value: "editorial",
    label: "Editorial",
    hint: "A magazine masthead, the couple as the headline and numbered sections.",
  },
  {
    value: "poster",
    label: "Poster",
    hint: "A full first page in colour or a cover photo, names in large type.",
  },
];

const FONTS: { value: NonNullable<Design["heading_font"]>; label: string }[] = [
  { value: "cormorant", label: "Cormorant Garamond" },
  { value: "playfair", label: "Playfair Display" },
  { value: "dm_serif", label: "DM Serif Display" },
  { value: "marcellus", label: "Marcellus" },
  { value: "cinzel", label: "Cinzel" },
  { value: "inter", label: "Inter" },
  { value: "manrope", label: "Manrope" },
  { value: "jost", label: "Jost" },
];
const SCRIPTS: { value: NonNullable<Design["script_font"]>; label: string }[] = [
  { value: "none", label: "None" },
  { value: "great_vibes", label: "Great Vibes" },
  { value: "alex_brush", label: "Alex Brush" },
];

/** The presets; they only change when the app is deployed. */
export function useDocumentTemplates() {
  return useQuery({
    queryKey: ["billing", "document-templates"],
    queryFn: () => call(api.GET("/api/v1/billing/document-templates")),
    staleTime: Infinity,
  });
}

function usePalettes(brand: string) {
  return useQuery({
    queryKey: ["billing", "document-palettes", brand],
    queryFn: () => call(api.POST("/api/v1/billing/document-palettes", { body: { brand } })),
    staleTime: Infinity,
    enabled: /^#[0-9a-f]{6}$/i.test(brand),
  });
}

/** A template's look, keeping what the studio added for this quote (cover photo, greeting). */
export function applyTemplate(t: Template, current: Design | null | undefined): Design {
  return {
    ...t.design,
    cover_image_key: current?.cover_image_key ?? null,
    greeting: current?.greeting ?? null,
  };
}

export function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (v: T) => void;
}) {
  return (
    <div role="group" aria-label={label} className="space-y-1.5">
      <p className="text-ink text-sm font-medium">{label}</p>
      <div className="border-line-strong inline-flex flex-wrap rounded-lg border p-0.5">
        {options.map((o) => (
          <button
            key={o.value}
            type="button"
            aria-pressed={value === o.value}
            onClick={() => onChange(o.value)}
            className={cn(
              "rounded-md px-3 py-1.5 text-sm transition-colors",
              value === o.value ? "bg-oxblood text-paper" : "text-ink hover:bg-surface-sunken",
            )}
          >
            {o.label}
          </button>
        ))}
      </div>
    </div>
  );
}

/**
 * The template grid: each card is a page-one thumbnail rendered from the real PDF template with sample
 * content. Picking one changes only the look; the quote's content and sections stay as they are.
 */
export function TemplatePicker({
  design,
  onPick,
}: {
  design: Design | null | undefined;
  onPick: (design: Design) => void;
}) {
  const templates = useDocumentTemplates();
  const [group, setGroup] = useState<Group | "all">("all");
  if (templates.isPending) {
    return <p className="text-ink-soft text-caption">Loading templates…</p>;
  }
  if (templates.isError) {
    return (
      <p className="text-danger text-caption">
        The templates didn&apos;t load. Reload the page to try again.
      </p>
    );
  }
  const shown = templates.data.filter((t) => group === "all" || t.group === group);
  return (
    <div className="@container space-y-3">
      <Segmented label="Style" value={group} options={GROUPS} onChange={setGroup} />
      <ul role="list" aria-label="Templates" className="grid grid-cols-2 gap-3 @lg:grid-cols-3">
        {shown.map((t) => {
          const on = design?.preset === t.id;
          return (
            <li key={t.id}>
              <button
                type="button"
                aria-pressed={on}
                onClick={() => onPick(applyTemplate(t, design))}
                className={cn(
                  "group bg-surface w-full rounded-xl border p-1.5 text-left transition-colors",
                  on ? "border-oxblood ring-oxblood ring-1" : "border-line hover:border-ink-soft",
                )}
              >
                {/* Thumbnails are sample documents rendered by the backend's own templates. */}
                <Image
                  src={`/document-templates/${t.id}.png`}
                  alt=""
                  width={480}
                  height={679}
                  sizes="200px"
                  className="border-line aspect-[480/679] w-full rounded-md border object-cover"
                />
                <span className="text-ink mt-1.5 block px-0.5 text-sm font-medium">{t.name}</span>
                <span className="text-ink-soft text-caption line-clamp-2 block px-0.5">{t.description}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function SchemePicker({ design, onChange }: { design: Design; onChange: (d: Design) => void }) {
  const brand = design.brand ?? DEFAULT_BRAND;
  const palettes = usePalettes(brand);
  if (!palettes.data) return null;
  return (
    <div className="@container">
      <div
        role="radiogroup"
        aria-label="Colour scheme"
        className="grid grid-cols-2 gap-2 @lg:grid-cols-3 @3xl:grid-cols-5"
      >
        {palettes.data.map((p) => {
          const on = (design.scheme ?? "light") === p.scheme;
          const c = p.colours;
          return (
            <button
              key={p.scheme}
              type="button"
              role="radio"
              aria-checked={on}
              onClick={() => onChange({ ...design, scheme: p.scheme, colours: {} })}
              className={cn(
                "bg-surface rounded-lg border p-1.5 text-left transition-colors",
                on ? "border-oxblood ring-oxblood ring-1" : "border-line hover:border-ink-soft",
              )}
            >
              {/* A miniature of the page in this scheme: document colours, not app colours. */}
              <span
                aria-hidden
                className="border-line block overflow-hidden rounded-md border"
                style={{ backgroundColor: c.paper }}
              >
                <span className="block h-3" style={{ backgroundColor: c.head }} />
                <span className="flex items-center gap-1 px-1.5 py-1.5">
                  <span className="h-1.5 flex-1 rounded-full" style={{ backgroundColor: c.ink }} />
                  <span className="size-2.5 rounded-full" style={{ backgroundColor: c.accent }} />
                </span>
                <span className="mx-1.5 mb-1.5 block h-2 rounded-sm" style={{ backgroundColor: c.tint }} />
              </span>
              <span className="text-ink mt-1 block text-sm">{p.label}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

function Section({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="border-line space-y-4 border-b pb-5">
      <div>
        <h4 className="text-ink text-sm font-semibold">{title}</h4>
        {hint ? <p className="text-ink-soft text-caption mt-0.5">{hint}</p> : null}
      </div>
      {children}
    </section>
  );
}

/**
 * Everything about the look once a template is chosen: brand colour and scheme, fonts, page layout,
 * shapes, and the cover photo and greeting the layouts use.
 */
export function DesignControls({
  design,
  onChange,
  studioBrand,
  uploadImage,
}: {
  design: Design;
  onChange: (d: Design) => void;
  studioBrand: string | null;
  /** Quotations only: without it the cover photo and greeting controls are left out (invoices). */
  uploadImage?: (file: File) => Promise<string>;
}) {
  const templates = useDocumentTemplates();
  const [busy, setBusy] = useState(false);
  const [cover, setCover] = useState<string | null>(null);
  const set = <K extends keyof Design>(k: K, v: Design[K]) => onChange({ ...design, [k]: v });
  const preset = templates.data?.find((t) => t.id === design.preset);
  const brand = design.brand ?? DEFAULT_BRAND;
  const layout = design.layout ?? "desk";
  const usesCover = layout === "cover" || layout === "crest" || layout === "poster";

  return (
    <>
      <Section title="Colour" hint="One brand colour makes the whole palette. Text is always kept readable.">
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Brand colour" htmlFor="dd-brand">
            <div className="flex items-center gap-2">
              <input
                type="color"
                aria-label="Pick the brand colour"
                value={brand}
                onChange={(e) => onChange({ ...design, brand: e.target.value, colours: {} })}
                className="border-line-strong size-10 cursor-pointer rounded-lg border bg-transparent p-1"
              />
              <Input
                id="dd-brand"
                className="w-28 font-mono"
                maxLength={7}
                defaultValue={brand}
                key={brand}
                onBlur={(e) => {
                  const v = e.target.value.trim();
                  if (/^#[0-9a-f]{6}$/i.test(v)) onChange({ ...design, brand: v.toLowerCase(), colours: {} });
                  else toast.error("Use a colour like #713f49.");
                }}
              />
            </div>
          </Field>
          {studioBrand && studioBrand.toLowerCase() !== brand.toLowerCase() ? (
            <Button
              type="button"
              variant="outline"
              onClick={() => onChange({ ...design, brand: studioBrand, colours: {} })}
            >
              Use my studio colour
            </Button>
          ) : null}
        </div>
        <SchemePicker design={design} onChange={onChange} />
        <FontColours design={design} onChange={onChange} />
      </Section>

      <Section title="Fonts" hint="Headings, body text, and an optional script for the couple's names.">
        <div className="@container">
          <div className="grid gap-4 @xl:grid-cols-3">
            <Field label="Headings" htmlFor="dd-head">
              <NativeSelect
                id="dd-head"
                value={design.heading_font ?? "cormorant"}
                onChange={(e) => set("heading_font", e.target.value as Design["heading_font"])}
              >
                {FONTS.map((f) => (
                  <option key={f.value} value={f.value}>
                    {f.label}
                  </option>
                ))}
              </NativeSelect>
            </Field>
            <Field label="Body" htmlFor="dd-body">
              <NativeSelect
                id="dd-body"
                value={design.body_font ?? "inter"}
                onChange={(e) => set("body_font", e.target.value as Design["body_font"])}
              >
                {FONTS.map((f) => (
                  <option key={f.value} value={f.value}>
                    {f.label}
                  </option>
                ))}
              </NativeSelect>
            </Field>
            <Field label="Couple's names" htmlFor="dd-script">
              <NativeSelect
                id="dd-script"
                value={design.script_font ?? "none"}
                onChange={(e) => set("script_font", e.target.value as Design["script_font"])}
              >
                {SCRIPTS.map((f) => (
                  <option key={f.value} value={f.value}>
                    {f.label}
                  </option>
                ))}
              </NativeSelect>
            </Field>
          </div>
        </div>
        <div className="flex flex-wrap gap-6">
          <Segmented
            label="Text size"
            value={design.scale ?? "regular"}
            options={[
              { value: "small", label: "Small" },
              { value: "regular", label: "Regular" },
              { value: "large", label: "Large" },
            ]}
            onChange={(v) => set("scale", v)}
          />
          <Segmented
            label="Headings in"
            value={design.heading_case ?? "as_typed"}
            options={[
              { value: "as_typed", label: "As typed" },
              { value: "capitals", label: "Capitals" },
            ]}
            onChange={(v) => set("heading_case", v)}
          />
        </div>
      </Section>

      <Section title="Layout and shapes">
        <Field label="Page layout" htmlFor="dd-layout" hint={LAYOUTS.find((l) => l.value === layout)?.hint}>
          <NativeSelect
            id="dd-layout"
            value={layout}
            onChange={(e) => set("layout", e.target.value as Design["layout"])}
          >
            {LAYOUTS.map((l) => (
              <option key={l.value} value={l.value}>
                {l.label}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <div className="flex flex-wrap gap-x-6 gap-y-4">
          <Segmented
            label="Tables"
            value={design.table ?? "lines"}
            options={[
              { value: "lines", label: "Lines" },
              { value: "boxed", label: "Boxed" },
              { value: "striped", label: "Striped" },
              { value: "open", label: "Open" },
            ]}
            onChange={(v) => set("table", v)}
          />
          <Segmented
            label="Total"
            value={design.total ?? "bar"}
            options={[
              { value: "bar", label: "Bar" },
              { value: "solid", label: "Solid" },
              { value: "outline", label: "Outline" },
            ]}
            onChange={(v) => set("total", v)}
          />
          <Segmented
            label="Corners"
            value={design.corners ?? "soft"}
            options={[
              { value: "square", label: "Square" },
              { value: "soft", label: "Soft" },
              { value: "round", label: "Round" },
            ]}
            onChange={(v) => set("corners", v)}
          />
          <Segmented
            label="Spacing"
            value={design.spacing ?? "regular"}
            options={[
              { value: "compact", label: "Compact" },
              { value: "regular", label: "Regular" },
              { value: "airy", label: "Airy" },
            ]}
            onChange={(v) => set("spacing", v)}
          />
          <Segmented
            label="Rules"
            value={design.rules ?? "thin"}
            options={[
              { value: "none", label: "None" },
              { value: "thin", label: "Thin" },
              { value: "double", label: "Double" },
            ]}
            onChange={(v) => set("rules", v)}
          />
          <Segmented
            label="Ornament"
            value={design.ornament ?? "none"}
            options={[
              { value: "none", label: "None" },
              { value: "divider", label: "Divider" },
              { value: "monogram", label: "Monogram" },
            ]}
            onChange={(v) => set("ornament", v)}
          />
        </div>
      </Section>

      {uploadImage ? (
        <Section
          title="Cover photo and greeting"
          hint={
            usesCover
              ? "The cover photo prints on this layout's first page."
              : "The cover photo prints on the Cover page and Crest layouts."
          }
        >
          <div className="space-y-2">
            {cover ? (
              // eslint-disable-next-line @next/next/no-img-element -- a local preview of the chosen file
              <img src={cover} alt="" className="border-line max-h-32 rounded-md border object-contain" />
            ) : design.cover_image_key ? (
              <p className="text-ink-soft text-caption">Cover photo added. It shows in the preview.</p>
            ) : null}
            <div className="flex flex-wrap items-start gap-2">
              <div className="min-w-0 flex-1">
                <FileDrop
                  accept="image/png,image/jpeg"
                  label={
                    design.cover_image_key
                      ? "Replace the cover photo"
                      : "Drop a cover photo here, or choose one"
                  }
                  hint="PNG or JPG, up to 2 MB. A wide photo works best."
                  busy={busy}
                  onFile={async (file) => {
                    if (file.type !== "image/png" && file.type !== "image/jpeg") {
                      toast.error("Use a PNG or JPG image.");
                      return;
                    }
                    if (file.size > 2 * 1024 * 1024) {
                      toast.error("The photo is over 2 MB. Use a smaller one.");
                      return;
                    }
                    setBusy(true);
                    try {
                      const key = await uploadImage(file);
                      setCover(URL.createObjectURL(file));
                      set("cover_image_key", key);
                    } catch (e) {
                      toast.error(e instanceof ApiError ? e.message : "The photo didn't upload. Try again.");
                    } finally {
                      setBusy(false);
                    }
                  }}
                />
              </div>
              {design.cover_image_key ? (
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => {
                    setCover(null);
                    set("cover_image_key", null);
                  }}
                >
                  Remove photo
                </Button>
              ) : null}
            </div>
          </div>
          <Field
            label="Greeting"
            htmlFor="dd-greeting"
            hint={'Opens the Letter layout. Empty prints "Dear" and the client\'s name.'}
          >
            <Input
              id="dd-greeting"
              maxLength={80}
              placeholder="e.g. Dear Priya and Arjun,"
              value={design.greeting ?? ""}
              onChange={(e) => set("greeting", e.target.value || null)}
            />
          </Field>
        </Section>
      ) : null}

      {preset ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-ink-soft text-caption">Started from the {preset.name} template.</p>
          <Button type="button" variant="ghost" onClick={() => onChange(applyTemplate(preset, design))}>
            <RotateCcw aria-hidden />
            Reset to template
          </Button>
        </div>
      ) : null}
    </>
  );
}

/**
 * The studio's own colour for body text and headings (owner request 2026-12-11). They go in
 * `colours` on top of the generated palette; the server keeps text readable (4.5:1) when it draws.
 */
function FontColours({ design, onChange }: { design: Design; onChange: (d: Design) => void }) {
  const colours = design.colours ?? {};
  const pick = (token: "ink" | "accent", value: string | null) => {
    const next = { ...colours };
    if (value) next[token] = value.toLowerCase();
    else delete next[token];
    onChange({ ...design, colours: next });
  };
  const rows = [
    { token: "ink" as const, label: "Text colour", fallback: "#292421" },
    { token: "accent" as const, label: "Heading colour", fallback: design.brand ?? DEFAULT_BRAND },
  ];
  return (
    <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
      {rows.map(({ token, label, fallback }) => (
        <div key={token} className="space-y-1.5">
          <Label htmlFor={`dd-${token}`}>{label}</Label>
          <div className="flex items-center gap-2">
            <input
              id={`dd-${token}`}
              type="color"
              value={colours[token] ?? fallback}
              onChange={(e) => pick(token, e.target.value)}
              className="border-line-strong size-10 cursor-pointer rounded-lg border bg-transparent p-1"
            />
            {colours[token] ? (
              <Button type="button" variant="ghost" size="sm" onClick={() => pick(token, null)}>
                Reset
              </Button>
            ) : (
              <span className="text-ink-muted text-caption">From the palette</span>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
