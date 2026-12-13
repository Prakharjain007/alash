"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Field } from "@/components/shared/form-layout";
import { SettingSwitch } from "@/components/shared/setting-row";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { useStudio, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { useRegion } from "@/lib/region";
import { cn } from "@/lib/utils";

import { QUOTE_ACCENTS, type QuoteAccent } from "./quote-accents";
import { DesignControls, TemplatePicker } from "./quote-templates";

type Labels = Required<S["InvoiceLabels"]>;
/** The design with every field filled in (the API fills defaults). */
type Layout = Required<Omit<S["InvoiceLayout"], "labels">> & { labels: Labels };
type Section = Layout["order"][number];

const SECTION_LABEL: Record<Section, string> = {
  notes: "Notes",
  bank: "Bank details",
  upi: "UPI QR to pay",
  signature: "Signature",
};

function useInvoiceDesign() {
  return useQuery({
    queryKey: ["billing", "invoice-design"],
    queryFn: () => call(api.GET("/api/v1/billing/invoices/design")),
  });
}

/** The invoice drawn with the design being edited (the latest invoice, or a sample). */
function InvoicePreview({ layout }: { layout: Layout }) {
  const body = JSON.stringify(layout);
  const [shown, setShown] = useState<{ body: string; src: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const urls = useRef<string[]>([]);
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      call(
        api.POST("/api/v1/billing/invoices/design/preview", {
          body: { layout: JSON.parse(body) as Layout },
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
          if (!controller.signal.aborted)
            setError(e instanceof ApiError ? e.message : "The preview couldn't update.");
        });
    }, 500);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [body]);
  useEffect(() => {
    const keep = shown?.src;
    urls.current = urls.current.filter((u) => {
      if (u === keep) return true;
      URL.revokeObjectURL(u);
      return false;
    });
  }, [shown]);
  useEffect(() => () => urls.current.forEach((u) => URL.revokeObjectURL(u)), []);
  return (
    <div className="flex min-h-0 flex-col gap-2">
      <p className="text-ink-soft text-caption" aria-live="polite">
        {error ??
          (!shown ? "Rendering the preview…" : shown.body === body ? "Preview is up to date." : "Updating…")}
      </p>
      {shown ? (
        <iframe
          title="Invoice preview"
          src={`${shown.src}#toolbar=0&navpanes=0&view=FitH`}
          className="border-line bg-surface h-[70dvh] w-full rounded-lg border"
        />
      ) : (
        <div className="border-line bg-surface h-[70dvh] w-full rounded-lg border" />
      )}
    </div>
  );
}

function Editor({ initial }: { initial: Layout }) {
  const [layout, setLayout] = useState<Layout>(initial);
  const [busy, setBusy] = useState(false);
  const qc = useQueryClient();
  const { gst } = useRegion();
  const brand = useStudio().data?.brand_color ?? null;
  const set = <K extends keyof Layout>(k: K, v: Layout[K]) => setLayout((l) => ({ ...l, [k]: v }));
  const setLabel = (k: keyof Layout["labels"], v: string) =>
    setLayout((l) => ({ ...l, labels: { ...l.labels, [k]: v } }));
  const move = (i: number, d: number) => {
    const order = [...layout.order];
    const [item] = order.splice(i, 1);
    order.splice(i + d, 0, item as Section);
    set("order", order);
  };
  const labelsOk = Object.values(layout.labels).every((v) => v.trim());
  const dirty = JSON.stringify(layout) !== JSON.stringify(initial);

  async function save() {
    setBusy(true);
    try {
      const saved = await call(api.PUT("/api/v1/billing/invoices/design", { body: { layout } }));
      qc.setQueryData(["billing", "invoice-design"], saved);
      toast.success("Invoice design saved. New invoices, receipts and booking sheets use it.");
    } catch (e) {
      showError(e, "Couldn't save the design.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(0,26rem)_minmax(0,1fr)]">
      <nav
        aria-label="Invoice design navigation"
        className="bg-surface border-line sticky top-16 z-10 flex gap-2 rounded-lg border p-1 lg:hidden"
      >
        <a href="#invoice-design-controls" className="flex-1 px-3 py-2 text-center text-sm font-medium">
          Edit design
        </a>
        <a href="#invoice-design-preview" className="flex-1 px-3 py-2 text-center text-sm font-medium">
          Preview
        </a>
      </nav>
      <div id="invoice-design-controls" className="min-w-0 scroll-mt-28 space-y-5">
        <fieldset className="space-y-3">
          <legend className="text-ink text-sm font-medium">Template</legend>
          <p className="text-ink-soft text-caption">
            Use the same templates as your quotations, or keep the classic invoice. Only the look changes;
            every figure stays. Invoices you issue from now on use it, and so do receipts and booking sheets.
            Invoices already issued keep the look they went out with.
          </p>
          <TemplatePicker design={layout.design} onPick={(d) => set("design", d)} />
          {layout.design ? (
            <Button type="button" variant="ghost" onClick={() => set("design", null)}>
              Use the classic invoice instead
            </Button>
          ) : null}
        </fieldset>
        {layout.design ? (
          <DesignControls design={layout.design} onChange={(d) => set("design", d)} studioBrand={brand} />
        ) : (
          <div role="radiogroup" aria-label="Accent colour" className="flex flex-wrap gap-2">
            {(Object.keys(QUOTE_ACCENTS) as QuoteAccent[]).map((key) => (
              <button
                key={key}
                type="button"
                role="radio"
                aria-checked={layout.accent === key}
                aria-label={QUOTE_ACCENTS[key].label}
                title={QUOTE_ACCENTS[key].label}
                onClick={() => set("accent", key)}
                className={cn(
                  "border-line size-9 rounded-full border-2",
                  layout.accent === key && "ring-burgundy ring-2 ring-offset-2",
                )}
                style={{
                  background:
                    key === "brand" ? (brand ?? QUOTE_ACCENTS.espresso.hex) : QUOTE_ACCENTS[key].hex,
                }}
              />
            ))}
          </div>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Paper" htmlFor="inv-page">
            <NativeSelect
              id="inv-page"
              value={layout.page_size}
              onChange={(e) => set("page_size", e.target.value as Layout["page_size"])}
            >
              <option value="a4">A4</option>
              <option value="letter">Letter</option>
            </NativeSelect>
          </Field>
          <Field label="Margins" htmlFor="inv-margins">
            <NativeSelect
              id="inv-margins"
              value={layout.margins}
              onChange={(e) => set("margins", e.target.value as Layout["margins"])}
            >
              <option value="narrow">Narrow</option>
              <option value="normal">Normal</option>
              <option value="wide">Wide</option>
            </NativeSelect>
          </Field>
        </div>
        <Field
          label="Title"
          htmlFor="inv-title"
          hint={gst ? "With a GSTIN and GST on the invoice, it always says TAX INVOICE." : undefined}
        >
          <Input
            id="inv-title"
            placeholder="INVOICE"
            maxLength={40}
            value={layout.title_text ?? ""}
            onChange={(e) => set("title_text", e.target.value || null)}
          />
        </Field>
        <fieldset className="space-y-3">
          <legend className="text-ink text-sm font-medium">Column names</legend>
          <div className="grid gap-3 sm:grid-cols-2">
            {(Object.keys(layout.labels) as (keyof Layout["labels"])[]).map((k) => (
              <Field
                key={k}
                label={k === "taxable" ? "Taxable value" : k[0]!.toUpperCase() + k.slice(1)}
                htmlFor={`inv-l-${k}`}
              >
                <Input
                  id={`inv-l-${k}`}
                  maxLength={40}
                  value={layout.labels[k]}
                  aria-invalid={!layout.labels[k].trim()}
                  onChange={(e) => setLabel(k, e.target.value)}
                />
              </Field>
            ))}
          </div>
        </fieldset>
        <div className="space-y-3">
          {gst ? (
            <SettingSwitch
              label="SAC code column"
              checked={layout.show_sac}
              onChange={(v) => set("show_sac", v)}
            />
          ) : null}
          <SettingSwitch
            label="Quantity and rate columns"
            checked={layout.show_quantity}
            onChange={(v) => set("show_quantity", v)}
          />
          <SettingSwitch
            label="Tax rate and tax columns"
            checked={layout.show_tax_columns}
            onChange={(v) => set("show_tax_columns", v)}
          />
          <SettingSwitch
            label="Received and balance due"
            help="Under the total"
            checked={layout.show_received}
            onChange={(v) => set("show_received", v)}
          />
        </div>
        <fieldset className="space-y-2">
          <legend className="text-ink text-sm font-medium">After the total, in this order</legend>
          <ul className="space-y-1.5">
            {layout.order.map((s, i) => {
              const hidden = layout.hidden.includes(s);
              return (
                <li key={s} className="border-line flex items-center gap-2 rounded-lg border px-3 py-1.5">
                  <span className={cn("flex-1 text-sm", hidden ? "text-ink-muted line-through" : "text-ink")}>
                    {SECTION_LABEL[s]}
                  </span>
                  <Button
                    type="button"
                    size="icon-sm"
                    variant="ghost"
                    aria-label={`Move ${SECTION_LABEL[s]} up`}
                    disabled={i === 0}
                    onClick={() => move(i, -1)}
                  >
                    <ArrowUp aria-hidden />
                  </Button>
                  <Button
                    type="button"
                    size="icon-sm"
                    variant="ghost"
                    aria-label={`Move ${SECTION_LABEL[s]} down`}
                    disabled={i === layout.order.length - 1}
                    onClick={() => move(i, 1)}
                  >
                    <ArrowDown aria-hidden />
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      set("hidden", hidden ? layout.hidden.filter((x) => x !== s) : [...layout.hidden, s])
                    }
                  >
                    {hidden ? "Show" : "Hide"}
                  </Button>
                </li>
              );
            })}
          </ul>
        </fieldset>
        <Field label="Footer line" htmlFor="inv-footer">
          <Input
            id="inv-footer"
            placeholder="This is a computer-generated invoice."
            maxLength={200}
            value={layout.footer_text ?? ""}
            onChange={(e) => set("footer_text", e.target.value || null)}
          />
        </Field>
        <div className="flex justify-end">
          <Button type="button" disabled={busy || !dirty || !labelsOk} onClick={save}>
            {busy ? "Saving…" : "Save invoice design"}
          </Button>
        </div>
      </div>
      <div id="invoice-design-preview" className="min-w-0 scroll-mt-28">
        <InvoicePreview layout={layout} />
      </div>
    </div>
  );
}

/** Settings, Billing: how invoices print, with a live preview of the latest invoice. */
export function InvoiceDesigner() {
  const design = useInvoiceDesign();
  if (design.isPending) return <RowsSkeleton rows={4} />;
  if (design.isError) return <ErrorState error={design.error} onRetry={() => design.refetch()} />;
  return <Editor initial={design.data.layout as Layout} />;
}
