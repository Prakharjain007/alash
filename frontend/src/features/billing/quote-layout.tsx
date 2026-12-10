"use client";

import {
  ArrowDown,
  ArrowUp,
  Heading,
  Image as ImageIcon,
  Minus,
  MoveVertical,
  Pilcrow,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { toast } from "sonner";

import { Field } from "@/components/shared/form-layout";
import { FileDrop } from "@/components/shared/file-drop";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { useStudio, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

import { QUOTE_ACCENTS, type QuoteAccent } from "./quote-accents";
import { DesignControls, TemplatePicker } from "./quote-templates";

export type QuoteLayout = Required<Omit<S["QuoteLayout"], "closing_note" | "title_text">> & {
  closing_note: string | null;
  title_text: string | null;
};
type Section = S["QuoteLayout"]["hidden"] extends (infer T)[] | undefined ? T : never;
type Block = S["QuoteBlock"];

/** Default headings, the same words the PDF prints when the studio hasn't renamed a section. */
export const SECTION_TITLES: Record<Section, string> = {
  programs: "Programs covered",
  deliverables: "Deliverables",
  complimentary: "Complimentary",
  price: "Quotation",
  add_ons: "Add-ons",
  notes: "Notes",
  payment_terms: "Payment policy",
  terms: "Terms and conditions",
};
const SECTIONS = Object.keys(SECTION_TITLES) as Section[];
const isSection = (x: string): x is Section => x in SECTION_TITLES;

export const DEFAULT_LAYOUT: QuoteLayout = {
  order: SECTIONS,
  hidden: [],
  headings: {},
  blocks: [],
  design: null,
  program_columns: 2,
  show_program_details: true,
  show_line_prices: true,
  show_discount: true,
  style: "classic",
  closing_note: null,
  accent: "espresso",
  font: "sans",
  page_size: "a4",
  margins: "normal",
  logo: "left",
  title_text: null,
  show_contact: true,
  show_links: true,
  show_bank: true,
  show_signature: true,
  show_footer: true,
};

/** A saved layout with anything missing filled from the defaults (older drafts have none). */
export function layoutFrom(saved: S["QuoteLayout"] | null | undefined): QuoteLayout {
  const blocks = saved?.blocks ?? [];
  const known = new Set<string>([...SECTIONS, ...blocks.map((b) => `block:${b.id}`)]);
  const order = [...new Set([...(saved?.order ?? []), ...known])].filter((x) => known.has(x));
  return {
    ...DEFAULT_LAYOUT,
    ...saved,
    blocks,
    order,
    closing_note: saved?.closing_note ?? null,
    title_text: saved?.title_text ?? null,
  } as QuoteLayout;
}

const BLOCK_KINDS: { kind: Block["kind"]; label: string; icon: typeof Heading }[] = [
  { kind: "heading", label: "Heading", icon: Heading },
  { kind: "text", label: "Text", icon: Pilcrow },
  { kind: "divider", label: "Divider", icon: Minus },
  { kind: "spacer", label: "Space", icon: MoveVertical },
  { kind: "image", label: "Photo", icon: ImageIcon },
];
const KIND_LABEL = Object.fromEntries(BLOCK_KINDS.map((b) => [b.kind, b.label])) as Record<
  Block["kind"],
  string
>;

const newId = () => Math.random().toString(36).slice(2, 10);

function Choice<T extends string | number>({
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
            key={String(o.value)}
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

function Toggle({
  id,
  label,
  hint,
  checked,
  onChange,
}: {
  id: string;
  label: string;
  hint?: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <div className="flex items-start justify-between gap-4">
      <div>
        <Label htmlFor={id} className="text-ink text-sm font-medium">
          {label}
        </Label>
        {hint ? <p className="text-ink-soft text-caption">{hint}</p> : null}
      </div>
      <Switch id={id} checked={checked} onCheckedChange={onChange} />
    </div>
  );
}

function Group({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="border-line space-y-4 border-b pb-5 last:border-b-0 last:pb-0">
      <div>
        <h4 className="text-ink text-sm font-semibold">{title}</h4>
        {hint ? <p className="text-ink-soft text-caption mt-0.5">{hint}</p> : null}
      </div>
      {children}
    </section>
  );
}

export async function uploadImage(file: File): Promise<string> {
  const type = file.type === "image/png" ? "image/png" : "image/jpeg";
  const ticket = await call(
    api.POST("/api/v1/billing/quotations/images/upload", {
      body: { content_type: type, size_bytes: file.size },
    }),
  );
  const put = await fetch(ticket.upload_url, { method: ticket.method, headers: ticket.headers, body: file });
  if (!put.ok) throw new Error("upload failed");
  return ticket.key;
}

function BlockEditor({ block, onChange }: { block: Block; onChange: (b: Block) => void }) {
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<string | null>(null);
  const id = `qb-${block.id}`;
  const sizes =
    block.kind === "spacer"
      ? [
          { value: "small" as const, label: "Small" },
          { value: "normal" as const, label: "Medium" },
          { value: "large" as const, label: "Large" },
        ]
      : [
          { value: "small" as const, label: "Small" },
          { value: "normal" as const, label: "Normal" },
          { value: "large" as const, label: "Large" },
        ];
  return (
    <div className="space-y-3">
      {block.kind === "heading" ? (
        <Input
          aria-label="Heading text"
          id={id}
          maxLength={200}
          placeholder="e.g. Why families choose us"
          value={block.text ?? ""}
          onChange={(e) => onChange({ ...block, text: e.target.value || null })}
        />
      ) : null}
      {block.kind === "text" ? (
        <Textarea
          aria-label="Paragraph text"
          id={id}
          rows={3}
          maxLength={1500}
          placeholder="Anything you like: your story, what's special about the package, a thank-you."
          value={block.text ?? ""}
          onChange={(e) => onChange({ ...block, text: e.target.value || null })}
        />
      ) : null}
      {block.kind === "image" ? (
        <div className="space-y-2">
          {preview ? (
            // eslint-disable-next-line @next/next/no-img-element -- a local preview of the chosen file
            <img src={preview} alt="" className="border-line max-h-28 rounded-md border object-contain" />
          ) : block.image_key ? (
            <p className="text-ink-soft text-caption">Image added. It shows in the preview.</p>
          ) : null}
          <FileDrop
            accept="image/png,image/jpeg"
            label={block.image_key ? "Replace the image" : "Drop an image here, or choose one"}
            hint="PNG or JPG, up to 2 MB."
            busy={busy}
            onFile={async (file) => {
              if (file.type !== "image/png" && file.type !== "image/jpeg") {
                toast.error("Use a PNG or JPG image.");
                return;
              }
              if (file.size > 2 * 1024 * 1024) {
                toast.error("The image is over 2 MB. Use a smaller one.");
                return;
              }
              setBusy(true);
              try {
                const key = await uploadImage(file);
                setPreview(URL.createObjectURL(file));
                onChange({ ...block, image_key: key });
              } catch (e) {
                toast.error(e instanceof ApiError ? e.message : "The image didn't upload. Try again.");
              } finally {
                setBusy(false);
              }
            }}
          />
        </div>
      ) : null}
      <div className="flex flex-wrap gap-4">
        {block.kind === "heading" || block.kind === "text" || block.kind === "image" ? (
          <Choice
            label="Align"
            value={block.align ?? "left"}
            options={[
              { value: "left", label: "Left" },
              { value: "center", label: "Centre" },
              { value: "right", label: "Right" },
            ]}
            onChange={(v) => onChange({ ...block, align: v })}
          />
        ) : null}
        {block.kind !== "divider" ? (
          <Choice
            label="Size"
            value={block.size ?? "normal"}
            options={sizes}
            onChange={(v) => onChange({ ...block, size: v })}
          />
        ) : null}
      </div>
    </div>
  );
}

/**
 * The quotation designer: colour, type, page, header, the order of sections and the studio's own
 * blocks (headings, text, dividers, space, images), prices and footer. Kept with each version, so a
 * sent quotation keeps its look. The live preview beside it is the real PDF.
 */
export function QuoteDesigner({
  layout,
  onChange,
}: {
  layout: QuoteLayout;
  onChange: (layout: QuoteLayout) => void;
}) {
  const studio = useStudio();
  const brand = studio.data?.brand_color ?? null;
  const hasLogo = Boolean(studio.data?.logo_url);
  const set = <K extends keyof QuoteLayout>(k: K, v: QuoteLayout[K]) => onChange({ ...layout, [k]: v });
  const blocks = new Map(layout.blocks.map((b) => [`block:${b.id}`, b]));
  const hidden = new Set(layout.hidden);
  const [open, setOpen] = useState<string | null>(null);

  const move = (i: number, delta: number) => {
    const order = [...layout.order];
    const [item] = order.splice(i, 1);
    order.splice(i + delta, 0, item);
    set("order", order);
  };
  const addBlock = (kind: Block["kind"]) => {
    if (layout.blocks.length >= 12) return toast.error("Up to 12 blocks on a quotation.");
    const block: Block = { id: newId(), kind, align: "left", size: "normal", text: null, image_key: null };
    const priceAt = layout.order.indexOf("price");
    const order = [...layout.order];
    order.splice(priceAt >= 0 ? priceAt : order.length, 0, `block:${block.id}`);
    onChange({ ...layout, blocks: [...layout.blocks, block], order });
    setOpen(`block:${block.id}`);
  };
  const updateBlock = (b: Block) =>
    set(
      "blocks",
      layout.blocks.map((x) => (x.id === b.id ? b : x)),
    );
  const removeBlock = (id: string) =>
    onChange({
      ...layout,
      blocks: layout.blocks.filter((b) => b.id !== id),
      order: layout.order.filter((x) => x !== `block:${id}`),
    });

  const saveDefault = async () => {
    try {
      await call(api.PUT("/api/v1/billing/quotations/default-layout", { body: { layout } }));
      toast.success("New quotations will start with this design");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't save the default design.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="bg-surface-sunken flex flex-wrap items-center justify-between gap-3 rounded-lg px-4 py-3">
        <p className="text-ink-soft text-sm">
          Like this design? Make it where every new quotation starts, including itemised or total-only prices.
        </p>
        <Button type="button" variant="outline" size="sm" onClick={saveDefault}>
          Use for new quotations
        </Button>
      </div>
      <Group
        title="Template"
        hint="Picking a template changes only the look. Your sections, prices and words stay as they are."
      >
        <TemplatePicker design={layout.design} onPick={(d) => set("design", d)} />
      </Group>
      {layout.design ? (
        <DesignControls
          design={layout.design}
          onChange={(d) => set("design", d)}
          studioBrand={brand}
          uploadImage={uploadImage}
        />
      ) : (
        <Group
          title="Classic look"
          hint="This quotation uses the classic design. Pick a template above for more layouts, colours and fonts."
        >
          <div role="radiogroup" aria-label="Accent colour" className="flex flex-wrap gap-2">
            {(Object.keys(QUOTE_ACCENTS) as QuoteAccent[]).map((key) => {
              const colour = key === "brand" ? (brand ?? QUOTE_ACCENTS.espresso.hex) : QUOTE_ACCENTS[key].hex;
              const on = layout.accent === key;
              return (
                <button
                  key={key}
                  type="button"
                  role="radio"
                  aria-checked={on}
                  onClick={() => set("accent", key)}
                  className={cn(
                    "flex items-center gap-2 rounded-full border px-2.5 py-1 text-sm transition-colors",
                    on
                      ? "border-oxblood bg-surface text-ink"
                      : "border-line text-ink-soft hover:border-ink-soft",
                  )}
                >
                  {/* The swatch shows the PDF's colour: document content, not an app colour. */}
                  <span className="size-4 rounded-full" style={{ backgroundColor: colour }} aria-hidden />
                  {QUOTE_ACCENTS[key].label}
                </button>
              );
            })}
          </div>
          <div className="flex flex-wrap gap-6">
            <Choice
              label="Type"
              value={layout.font}
              options={[
                { value: "sans", label: "Modern (sans)" },
                { value: "serif", label: "Classic (serif)" },
              ]}
              onChange={(v) => set("font", v)}
            />
            <Choice
              label="Spacing"
              value={layout.style}
              options={[
                { value: "classic", label: "Roomy" },
                { value: "compact", label: "Compact" },
              ]}
              onChange={(v) => set("style", v)}
            />
          </div>
        </Group>
      )}

      <Group title="Page">
        <div className="flex flex-wrap gap-6">
          <Choice
            label="Paper"
            value={layout.page_size}
            options={[
              { value: "a4", label: "A4" },
              { value: "letter", label: "US Letter" },
            ]}
            onChange={(v) => set("page_size", v)}
          />
          <Choice
            label="Margins"
            value={layout.margins}
            options={[
              { value: "narrow", label: "Narrow" },
              { value: "normal", label: "Normal" },
              { value: "wide", label: "Wide" },
            ]}
            onChange={(v) => set("margins", v)}
          />
        </div>
      </Group>

      <Group title="Header">
        <Choice
          label="Logo"
          value={layout.logo}
          options={[
            { value: "left", label: "Left" },
            { value: "center", label: "Centred" },
            { value: "none", label: "Hide" },
          ]}
          onChange={(v) => set("logo", v)}
        />
        {!hasLogo && layout.logo !== "none" ? (
          <p className="text-ink-soft text-caption">
            No logo yet.{" "}
            <Link href="/settings/studio" className="text-ink hover:text-burgundy font-medium underline">
              Add your logo
            </Link>{" "}
            to print it here.
          </p>
        ) : null}
        <Field label="Title" htmlFor="ql-title" hint='The big word in the header. Empty prints "QUOTATION".'>
          <Input
            id="ql-title"
            maxLength={30}
            placeholder="QUOTATION"
            value={layout.title_text ?? ""}
            onChange={(e) => set("title_text", e.target.value || null)}
          />
        </Field>
        <Toggle
          id="ql-contact"
          label="Address, phone, email and GSTIN"
          checked={layout.show_contact}
          onChange={(v) => set("show_contact", v)}
        />
        <Toggle
          id="ql-links"
          label="Social links"
          hint="Instagram, WhatsApp, website, from your studio profile."
          checked={layout.show_links}
          onChange={(v) => set("show_links", v)}
        />
      </Group>

      <Group
        title="Sections and blocks, in print order"
        hint="Rename a heading, hide what you don't need, move things up or down, or add your own heading, text, divider, space or photo (PNG or JPG up to 2 MB). Empty sections never print."
      >
        <ol className="border-line divide-line divide-y rounded-lg border">
          {layout.order.map((item, i) => {
            const block = blocks.get(item);
            const arrows = (
              <>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Move ${block ? KIND_LABEL[block.kind] : SECTION_TITLES[item as Section]} up`}
                  disabled={i === 0}
                  onClick={() => move(i, -1)}
                >
                  <ArrowUp className="size-4" aria-hidden />
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Move ${block ? KIND_LABEL[block.kind] : SECTION_TITLES[item as Section]} down`}
                  disabled={i === layout.order.length - 1}
                  onClick={() => move(i, 1)}
                >
                  <ArrowDown className="size-4" aria-hidden />
                </Button>
              </>
            );
            if (block) {
              const editing = open === item;
              const summary =
                block.kind === "image"
                  ? block.image_key
                    ? "Image"
                    : "No image yet"
                  : block.kind === "divider" || block.kind === "spacer"
                    ? KIND_LABEL[block.kind]
                    : block.text || `Empty ${KIND_LABEL[block.kind].toLowerCase()}`;
              return (
                <li key={item} className="bg-champagne-subtle/40 space-y-3 px-3 py-2">
                  <div className="flex items-center gap-2">
                    <span className="text-ink-muted w-5 text-sm tabular-nums">{i + 1}</span>
                    <button
                      type="button"
                      aria-expanded={editing}
                      onClick={() => setOpen(editing ? null : item)}
                      className="hover:bg-surface-sunken min-w-0 flex-1 rounded-md px-2 py-1.5 text-left text-sm"
                    >
                      <span className="text-champagne-deep font-medium">{KIND_LABEL[block.kind]}</span>{" "}
                      <span className="text-ink-soft line-clamp-1">{summary}</span>
                    </button>
                    {arrows}
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Remove ${KIND_LABEL[block.kind].toLowerCase()} block`}
                      onClick={() => removeBlock(block.id)}
                    >
                      <Trash2 className="size-4" aria-hidden />
                    </Button>
                  </div>
                  {editing ? <BlockEditor block={block} onChange={updateBlock} /> : null}
                </li>
              );
            }
            if (!isSection(item)) return null;
            const isPrice = item === "price";
            const shown = isPrice || !hidden.has(item);
            return (
              <li key={item} className="flex flex-wrap items-center gap-2 px-3 py-2">
                <span className="text-ink-muted w-5 text-sm tabular-nums">{i + 1}</span>
                <Input
                  aria-label={`Heading for ${SECTION_TITLES[item]}`}
                  className={cn("h-9 min-w-40 flex-1", !shown && "text-ink-muted")}
                  placeholder={SECTION_TITLES[item]}
                  maxLength={40}
                  value={layout.headings[item] ?? ""}
                  onChange={(e) => {
                    const headings = { ...layout.headings };
                    if (e.target.value.trim()) headings[item] = e.target.value;
                    else delete headings[item];
                    set("headings", headings);
                  }}
                />
                <div className="flex items-center gap-1">
                  <Switch
                    checked={shown}
                    disabled={isPrice}
                    aria-label={
                      isPrice
                        ? "The price always prints"
                        : `Print ${layout.headings[item] || SECTION_TITLES[item]}`
                    }
                    onCheckedChange={(on) =>
                      set("hidden", on ? layout.hidden.filter((s) => s !== item) : [...layout.hidden, item])
                    }
                  />
                  {arrows}
                </div>
              </li>
            );
          })}
        </ol>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-ink-soft text-sm">Add:</span>
          {BLOCK_KINDS.map(({ kind, label, icon: Icon }) => (
            <Button key={kind} type="button" variant="outline" size="sm" onClick={() => addBlock(kind)}>
              <Icon data-icon="inline-start" aria-hidden /> {label}
            </Button>
          ))}
        </div>
      </Group>

      <Group title="Programs and prices">
        <Choice
          label="Programs"
          value={layout.program_columns}
          options={[
            { value: 2, label: "Two columns" },
            { value: 1, label: "One column" },
          ]}
          onChange={(v) => set("program_columns", v)}
        />
        <Toggle
          id="ql-details"
          label="Dates and venues under each program"
          hint="Off keeps the programs short, e.g. when dates aren't final."
          checked={layout.show_program_details}
          onChange={(v) => set("show_program_details", v)}
        />
        <Toggle
          id="ql-prices"
          label="Show add-on prices line by line"
          hint="Off: add-ons the family chose fold into the package price, and optional ones show without prices."
          checked={layout.show_line_prices}
          onChange={(v) => set("show_line_prices", v)}
        />
        <Toggle
          id="ql-discount"
          label="Show the discount"
          hint="Off: the price prints after the discount, as one figure."
          checked={layout.show_discount}
          onChange={(v) => set("show_discount", v)}
        />
      </Group>

      <Group title="Footer">
        <Toggle
          id="ql-bank"
          label="Bank details"
          hint="From the letterhead in billing settings."
          checked={layout.show_bank}
          onChange={(v) => set("show_bank", v)}
        />
        <Toggle
          id="ql-signature"
          label="Signature"
          hint="The letterhead's signature image, above Authorised signatory."
          checked={layout.show_signature}
          onChange={(v) => set("show_signature", v)}
        />
        <Toggle
          id="ql-footer"
          label='"This is a quotation, not a tax invoice" and the validity date'
          checked={layout.show_footer}
          onChange={(v) => set("show_footer", v)}
        />
        <Field label="Closing note" htmlFor="ql-closing" hint="Optional. Printed above the signature.">
          <Textarea
            id="ql-closing"
            rows={2}
            maxLength={300}
            placeholder="e.g. Thank you for considering us for your wedding."
            value={layout.closing_note ?? ""}
            onChange={(e) => set("closing_note", e.target.value || null)}
          />
        </Field>
      </Group>
    </div>
  );
}

/**
 * The live PDF preview: the server renders the maker's current content (saved or not) half a second
 * after the last change, and the last good preview stays on screen until the next one is ready.
 * The API never lets its PDFs be framed, so the page shows a local copy of the file.
 */
export function QuotePreview({
  quotationId,
  content,
  paused,
  className,
}: {
  quotationId: string;
  content: S["QuoteContent"];
  /** A reason the content can't be rendered right now (e.g. an amount that isn't a number). */
  paused?: string | null;
  className?: string;
}) {
  const body = JSON.stringify(content);
  const [shown, setShown] = useState<{ body: string; src: string } | null>(null);
  const [error, setError] = useState<{ body: string; message: string } | null>(null);
  // Every object URL made, so each can be released once it's no longer on screen.
  const urls = useRef<string[]>([]);

  useEffect(() => {
    if (paused) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      call(
        api.POST("/api/v1/billing/quotations/{quotation_id}/preview", {
          params: { path: { quotation_id: quotationId } },
          body: { content: JSON.parse(body) as S["QuoteContent"] },
          parseAs: "blob",
          signal: controller.signal,
        }),
      )
        .then((blob) => {
          const src = URL.createObjectURL(blob as Blob);
          urls.current.push(src);
          setShown({ body, src });
          setError(null);
        })
        .catch((e: unknown) => {
          if (controller.signal.aborted) return;
          setError({ body, message: e instanceof ApiError ? e.message : "The preview couldn't update." });
        });
    }, 500);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [body, quotationId, paused]);

  // Release old previews once a newer one is showing, and all of them on leaving.
  useEffect(() => {
    const keep = shown?.src;
    urls.current = urls.current.filter((u) => {
      if (u === keep) return true;
      URL.revokeObjectURL(u);
      return false;
    });
  }, [shown]);
  useEffect(() => () => urls.current.forEach((u) => URL.revokeObjectURL(u)), []);

  const status = paused
    ? `Preview paused: ${paused}`
    : error && error.body === body
      ? error.message
      : !shown
        ? "Rendering the preview…"
        : shown.body === body
          ? "Preview is up to date."
          : "Updating the preview…";
  return (
    <div className={cn("flex min-h-0 flex-col gap-2", className)}>
      <p className="text-ink-soft text-caption" aria-live="polite">
        {status}
      </p>
      <div className="relative min-h-0 flex-1">
        {shown ? (
          <iframe
            title="Quotation preview"
            src={`${shown.src}#toolbar=0&navpanes=0&view=FitH`}
            className="border-line bg-surface h-[70dvh] w-full rounded-lg border lg:h-full"
          />
        ) : (
          <div className="border-line bg-surface h-[70dvh] w-full rounded-lg border lg:h-full" />
        )}
      </div>
    </div>
  );
}
