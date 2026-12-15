"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { Plus, Sparkles, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Controller, useFieldArray, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Field, FormActions, FormSection, FormSections } from "@/components/shared/form-layout";
import { RowActions } from "@/components/shared/row-actions";
import { FieldError } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { DatePicker } from "@/components/shared/date-picker";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { useCan } from "@/features/auth/me-context";
import { ClientDialog } from "@/features/clients/client-dialog";
import { useBooking, useBookings, useClients, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatDate, formatPaise, paiseToRupeesInput, rupeesToPaise, toIsoDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useRegion } from "@/lib/region";

import {
  billingKeys,
  METHOD_LABELS,
  usePayments,
  useProfiles,
  useQuotation,
  useQuoteInvoiceLines,
  useRefreshBilling,
  useStates,
} from "./api";
import { InvoicePreviewSheet } from "./invoice-preview";

const RATES = [0, 5, 12, 18, 28] as const;
const PHOTOGRAPHY_SAC = "998386"; // photography and videography services
/** Line item columns on wide screens: description, SAC, qty, price, GST rate, remove. */
const LINE_GRID = "xl:grid-cols-[minmax(0,1fr)_5.5rem_4.5rem_7.5rem_5.5rem_4.5rem]";
/** Outside India (US pilot): no SAC code column, and the tax rate is typed in. */
const LINE_GRID_PLAIN = "xl:grid-cols-[minmax(0,1fr)_4.5rem_7.5rem_5.5rem_4.5rem]";

const schema = z
  .object({
    business_profile_id: z.string(),
    client_id: z.string().min(1, "Choose a client"),
    order_id: z.string(),
    issue_date: z.string().min(1, "Pick a date"),
    due_date: z.string(),
    place_of_supply: z.string(),
    tax_mode: z.enum(["exclusive", "inclusive", "none"]),
    notes: z.string().max(500),
    apply_payment_ids: z.array(z.string()),
    lines: z
      .array(
        z.object({
          description: z.string().trim().min(1, "Describe the item").max(300),
          sac_code: z.string().regex(/^(\d{4,8})?$/, "4 to 8 digits"),
          quantity: z.coerce.number().int().min(1, "At least 1").max(10000),
          price: z.string().refine((v) => rupeesToPaise(v) !== null, "Enter a price"),
          gst_rate: z.coerce
            .number()
            .min(0, "Can't be negative")
            .max(30, "At most 30%")
            .refine((r) => Math.round(r * 100) === r * 100, "Use at most 2 decimals"),
        }),
      )
      .min(1)
      .max(50),
  })
  .refine((v) => !v.due_date || v.due_date >= v.issue_date, {
    message: "Due date is before the issue date",
    path: ["due_date"],
  });

type Input = z.input<typeof schema>;
type Output = z.output<typeof schema>;

/**
 * Preview only; the server recomputes every amount with the same rules (backend gst.py). Rates
 * are worked in basis points so 8.25% stays exact.
 */
function preview(values: Input, intraState: boolean) {
  const half = (n: number, d: number) => Math.floor((2 * n + d) / (2 * d));
  let taxable = 0;
  let tax = 0;
  for (const line of values.lines ?? []) {
    const gross = Number(line.quantity || 0) * (rupeesToPaise(String(line.price ?? "")) ?? 0);
    const bp = Math.round(Number(line.gst_rate || 0) * 100);
    if (values.tax_mode === "none" || bp === 0) taxable += gross;
    else if (values.tax_mode === "exclusive") {
      taxable += gross;
      tax += half(gross * bp, 10_000);
    } else {
      const t = half(gross * 10_000, 10_000 + bp);
      taxable += t;
      tax += gross - t;
    }
  }
  return {
    taxable,
    tax,
    cgst: intraState ? Math.floor(tax / 2) : 0,
    igst: intraState ? 0 : tax,
    total: taxable + tax,
  };
}

export function InvoiceForm({
  invoice,
  defaults,
}: {
  invoice?: S["InvoiceOut"];
  defaults?: { clientId?: string; orderId?: string; quotationId?: string };
}) {
  const { symbol, gst } = useRegion();
  const router = useRouter();
  const can = useCan();
  const [clientDialog, setClientDialog] = useState(false);
  const [recentClient, setRecentClient] = useState<S["ClientOut"]>();
  const refresh = useRefreshBilling();
  const profiles = useProfiles();
  // India: SAC 998386 and 18% GST to start. US pilot: no SAC, and the letterhead's usual tax rate.
  const sac = gst ? PHOTOGRAPHY_SAC : "";
  const defaultProfile = profiles.data?.find((p) => p.is_default) ?? profiles.data?.[0];
  const usualRate = () => (gst ? 18 : (defaultProfile?.default_gst_rate ?? 0));
  const states = useStates();
  const clients = useClients("", 0, 100);
  const clientOptions = clients.data?.items ?? [];
  const options =
    recentClient && !clientOptions.some((client) => client.id === recentClient.id)
      ? [...clientOptions, recentClient]
      : clientOptions;
  const [error, setError] = useState<string | null>(null);
  const form = useForm<Input, unknown, Output>({
    resolver: zodResolver(schema),
    defaultValues: {
      business_profile_id: invoice?.business_profile.id ?? "",
      client_id: invoice?.client_id ?? defaults?.clientId ?? "",
      order_id: invoice?.order_id ?? defaults?.orderId ?? "",
      issue_date: invoice?.issue_date ?? toIsoDate(new Date()),
      due_date: invoice?.due_date ?? "",
      place_of_supply: invoice?.place_of_supply ?? "",
      tax_mode: invoice?.tax_mode ?? "exclusive",
      notes: invoice?.notes ?? "",
      apply_payment_ids: [],
      lines: invoice?.lines.map((l) => ({
        description: l.description,
        sac_code: l.sac_code ?? "",
        quantity: l.quantity,
        price: paiseToRupeesInput(l.unit_price_paise),
        gst_rate: l.gst_rate,
      })) ?? [{ description: "", sac_code: sac, quantity: 1, price: "", gst_rate: usualRate() }],
    },
  });
  const lines = useFieldArray({ control: form.control, name: "lines" });
  const values = useWatch({ control: form.control }) as Input;
  const bookings = useBookings({ q: "", offset: 0, client_id: values.client_id || undefined });
  const profile = profiles.data?.find((p) => p.id === values.business_profile_id) ?? defaultProfile;
  const place = values.place_of_supply || profile?.state_code || "";
  // Outside India there is one plain tax, shown like IGST (never split).
  const totals = preview(values, gst && (!profile?.state_code || place === profile.state_code));
  const stateName = (code: string) => states.data?.find((s) => s.code === code)?.name ?? code;

  // --- connected to the booking and to money already received (new invoices only) -------------
  const creating = !invoice;
  const booking = useBooking(values.order_id ?? "", creating && Boolean(values.order_id));
  const received = usePayments(
    { client_id: values.client_id || undefined, unlinked: true },
    creating && Boolean(values.client_id),
  );
  const eligible = (received.data?.items ?? []).filter(
    (p) => !values.order_id || !p.order_id || p.order_id === values.order_id,
  );
  const applied = new Set(values.apply_payment_ids ?? []);
  const appliedPaise = eligible.filter((p) => applied.has(p.id)).reduce((sum, p) => sum + p.amount_paise, 0);

  function fillFromBooking(b: S["OrderOut"]) {
    const what = b.package_name ? `${b.title} (${b.package_name} package)` : b.title;
    form.setValue("lines", [
      {
        description: `Wedding photography: ${what}`,
        sac_code: sac,
        quantity: 1,
        price: b.total_amount_paise ? paiseToRupeesInput(b.total_amount_paise) : "",
        gst_rate: usualRate(),
      },
    ]);
    const fns = b.functions
      .map((f) => `${f.name} ${f.event_date ? formatDate(f.event_date) : "(date to be decided)"}`)
      .join(", ");
    if (!form.getValues("notes") && fns) form.setValue("notes", `Functions covered: ${fns}.`.slice(0, 500));
  }

  // Arriving from a booking ("Create invoice" on its Money tab): fill the line once and tick the
  // payments already received for that booking. Both stay editable.
  // Dropdown options arrive after the form mounts; re-apply the chosen values once they do, so a
  // booking or client picked in advance (e.g. "Create invoice" on a booking) shows as selected.
  useEffect(() => {
    for (const name of ["client_id", "order_id", "business_profile_id"] as const) {
      const v = form.getValues(name);
      if (v) form.setValue(name, v);
    }
    // A new invoice starts on the default letterhead. Left empty, the list would show the first one
    // while the server used the default, and the GST split could differ from what was shown.
    if (!form.getValues("business_profile_id") && defaultProfile)
      form.setValue("business_profile_id", defaultProfile.id);
  }, [clients.data, bookings.data, profiles.data, defaultProfile, form]);

  // From a quotation ("Create invoice" on the booking's Quotation tab): bill what was quoted.
  const quotation = useQuotation(creating ? defaults?.quotationId : undefined);
  // A quotation made in the app brings its items (the agreed version's, discount spread over them).
  const accepted = quotation.data?.accepted_version ?? quotation.data?.client_accepted_version;
  const agreed = quotation.data?.versions.find((version) => version.version === accepted);
  const itemised = agreed
    ? agreed.kind === "built"
    : Boolean(quotation.data?.versions.some((v) => v.kind === "built"));
  const quoteLines = useQuoteInvoiceLines(defaults?.quotationId, creating && itemised);
  const quoteFilled = useRef(false);
  useEffect(() => {
    if (!creating || quoteFilled.current || !quotation.data) return;
    const current = form.getValues("lines");
    if (current.length !== 1 || current[0].description || current[0].price) return;
    if (itemised) {
      if (!quoteLines.data || profiles.isPending) return; // wait for both the items and their letterhead
      quoteFilled.current = true;
      const letterhead = quoteLines.data.business_profile_id;
      if (letterhead && profiles.data?.some((p) => p.id === letterhead))
        form.setValue("business_profile_id", letterhead);
      form.setValue("tax_mode", quoteLines.data.tax_mode);
      form.setValue(
        "lines",
        quoteLines.data.lines.map((li) => ({
          description: li.description,
          sac_code: sac,
          quantity: li.quantity ?? 1,
          price: paiseToRupeesInput(li.unit_price_paise),
          gst_rate: li.gst_rate ?? usualRate(),
        })),
      );
      return;
    }
    const currentAccepted = agreed?.version === quotation.data.current_version;
    const amount = agreed
      ? (agreed.total_paise ?? (currentAccepted ? quotation.data.amount_paise : null))
      : (quotation.data.amount_paise ?? booking.data?.total_amount_paise ?? null);
    if (!agreed && quotation.data.amount_paise === null && !booking.data && values.order_id) return;
    quoteFilled.current = true;
    if (agreed) form.setValue("tax_mode", "none");
    form.setValue("lines", [
      {
        description: quotation.data.title,
        sac_code: sac,
        quantity: 1,
        price: amount ? paiseToRupeesInput(amount) : "",
        gst_rate: agreed ? 0 : usualRate(),
      },
    ]);
  });

  // US pilot: once letterheads load, start a new invoice's blank line at the usual tax rate.
  const rateFilled = useRef(false);
  useEffect(() => {
    if (gst || !creating || rateFilled.current || !profiles.data) return;
    rateFilled.current = true;
    const current = form.getValues("lines");
    if (current.length === 1 && !current[0].description && !current[0].price)
      form.setValue("lines.0.gst_rate", usualRate());
  });

  const autoFilled = useRef(false);
  useEffect(() => {
    if (!creating || autoFilled.current || defaults?.quotationId || !booking.data) return;
    if (booking.data.id !== defaults?.orderId) return;
    autoFilled.current = true;
    const current = form.getValues("lines");
    if (current.length === 1 && !current[0].description && !current[0].price) fillFromBooking(booking.data);
  });
  const autoApplied = useRef("");
  useEffect(() => {
    const key = `${values.client_id}|${values.order_id}`;
    if (!creating || !received.data || autoApplied.current === key) return;
    autoApplied.current = key;
    form.setValue(
      "apply_payment_ids",
      values.order_id ? eligible.filter((p) => p.order_id === values.order_id).map((p) => p.id) : [],
    );
  });

  const needsLetterheadState = Boolean(gst && profile && !profile.state_code && values.tax_mode !== "none");

  function fail(message: string) {
    setError(message);
    toast.error(message);
  }

  const onSubmit = form.handleSubmit(async (v) => {
    setError(null);
    if (needsLetterheadState)
      return fail(
        "Save your studio's state on the letterhead first (in the Letterhead and GST card), or choose No GST.",
      );
    if (creating && appliedPaise > totals.total)
      return fail("The payments you ticked add up to more than this invoice. Untick one or raise the total.");
    const body: S["InvoiceIn"] = {
      business_profile_id: v.business_profile_id || null,
      client_id: v.client_id,
      order_id: v.order_id || null,
      quotation_id: invoice?.quotation_id ?? defaults?.quotationId ?? null,
      issue_date: v.issue_date,
      due_date: v.due_date || null,
      place_of_supply: v.place_of_supply || null,
      tax_mode: v.tax_mode,
      notes: v.notes.trim() || null,
      apply_payment_ids: invoice ? [] : v.apply_payment_ids,
      lines: v.lines.map((l) => ({
        description: l.description,
        sac_code: l.sac_code || null,
        quantity: l.quantity,
        unit_price_paise: rupeesToPaise(l.price) ?? 0,
        gst_rate: (v.tax_mode === "none" ? 0 : l.gst_rate) as S["LineIn"]["gst_rate"],
      })),
    };
    try {
      const saved = invoice
        ? await call(
            api.PUT("/api/v1/billing/invoices/{invoice_id}", {
              params: { path: { invoice_id: invoice.id } },
              body,
            }),
          )
        : await call(api.POST("/api/v1/billing/invoices", { body }));
      refresh();
      toast.success(
        invoice
          ? `Invoice ${saved.number} revised (version ${saved.version})`
          : `Invoice ${saved.number} created`,
      );
      router.push(`/billing/invoices/${saved.id}`);
    } catch (e) {
      fail(
        e instanceof ApiError
          ? (Object.values(e.fieldErrors())[0] ?? e.message)
          : "Couldn't save the invoice.",
      );
    }
  });

  const errors = form.formState.errors;
  const newLine = () =>
    lines.append({ description: "", sac_code: sac, quantity: 1, price: "", gst_rate: usualRate() });
  /** Enter in an item's box goes to the next item's description, adding a new item after the last
   * (instead of submitting the whole invoice half-typed). */
  function nextLine(e: React.KeyboardEvent<HTMLLIElement>, i: number) {
    if (e.key !== "Enter" || e.nativeEvent.isComposing || !(e.target instanceof HTMLInputElement)) return;
    e.preventDefault();
    if (i === lines.fields.length - 1) newLine();
    else form.setFocus(`lines.${i + 1}.description`);
  }
  const lineAmount = (i: number) => {
    const l = values.lines?.[i];
    const price = rupeesToPaise(String(l?.price ?? ""));
    return price === null || !String(l?.price ?? "").trim()
      ? null
      : Math.trunc(Number(l?.quantity) || 0) * price;
  };

  // --- the live PDF preview (the server draws exactly what saving would) -----------------------
  const previewBody: S["InvoiceIn"] = {
    business_profile_id: values.business_profile_id || null,
    client_id: values.client_id ?? "",
    order_id: values.order_id || null,
    quotation_id: invoice?.quotation_id ?? defaults?.quotationId ?? null,
    issue_date: values.issue_date ?? "",
    due_date:
      values.due_date && values.issue_date && values.due_date >= values.issue_date ? values.due_date : null,
    place_of_supply: values.place_of_supply || null,
    tax_mode: values.tax_mode ?? "exclusive",
    notes: values.notes?.trim() || null,
    apply_payment_ids: invoice ? [] : (values.apply_payment_ids ?? []),
    lines: (values.lines ?? []).map((l) => ({
      description: l.description?.trim() || "Item",
      sac_code: /^\d{4,8}$/.test(l.sac_code ?? "") ? l.sac_code : null,
      quantity: Math.max(1, Math.trunc(Number(l.quantity) || 1)),
      unit_price_paise: rupeesToPaise(String(l.price ?? "")) ?? 0,
      gst_rate: (values.tax_mode === "none" ? 0 : Number(l.gst_rate) || 0) as S["LineIn"]["gst_rate"],
    })),
  };
  const quoteImportError = Boolean(
    defaults?.quotationId && (quotation.isError || (itemised && quoteLines.isError)),
  );
  const quoteImportPending = Boolean(
    defaults?.quotationId &&
    creating &&
    (quotation.isPending || (itemised && (quoteLines.isPending || profiles.isPending))),
  );
  const previewPaused =
    quoteImportPending || quoteImportError
      ? "Load the quotation before previewing the invoice."
      : !values.client_id
        ? "Choose a client to see the invoice."
        : !values.issue_date
          ? "Pick the invoice date to see the invoice."
          : needsLetterheadState
            ? "Save your studio's state on the letterhead to see the invoice with GST."
            : (values.lines ?? []).some((l) => rupeesToPaise(String(l.price ?? "")) === null)
              ? "Enter a price on every item to see the invoice."
              : null;
  const previewProps = { body: previewBody, invoiceId: invoice?.id, paused: previewPaused };

  return (
    <>
      <ClientDialog
        open={clientDialog}
        onOpenChange={setClientDialog}
        announceSave={false}
        onSaved={(client) => {
          setRecentClient(client);
          form.setValue("client_id", client.id, { shouldValidate: true });
          form.setValue("order_id", "");
          form.setValue("apply_payment_ids", []);
        }}
      />
      <form onSubmit={onSubmit} noValidate className="space-y-6">
        {agreed && (
          <Alert>
            <AlertDescription>
              Using accepted quotation version {agreed.version}.
              {agreed.kind !== "built" &&
                " Review the amount and tax against the uploaded quotation before saving."}
            </AlertDescription>
          </Alert>
        )}
        {quoteImportPending && (
          <p role="status" className="text-ink-soft text-sm">
            Loading quotation prices…
          </p>
        )}
        {quoteImportError && (
          <Alert variant="destructive">
            <AlertDescription>
              The quotation could not be loaded.{" "}
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  if (quotation.isError) void quotation.refetch();
                  else void quoteLines.refetch();
                }}
              >
                Retry quotation
              </Button>
            </AlertDescription>
          </Alert>
        )}
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <FormSections>
          <FormSection title="Client and dates" description="Who the invoice is for and when it is due.">
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Bill to" required htmlFor="inv-client" error={errors.client_id?.message}>
                <Controller
                  name="client_id"
                  control={form.control}
                  render={({ field }) => (
                    <NativeSelect
                      id="inv-client"
                      {...field}
                      onChange={(event) => {
                        field.onChange(event.target.value);
                        form.setValue("order_id", "");
                        form.setValue("apply_payment_ids", []);
                      }}
                    >
                      <option value="">Choose a client</option>
                      {options.map((client) => (
                        <option key={client.id} value={client.id}>
                          {client.full_name}
                        </option>
                      ))}
                    </NativeSelect>
                  )}
                />
                {recentClient && recentClient.id === values.client_id && (
                  <p role="status" className="text-ink-soft text-sm">
                    {recentClient.full_name} added and selected.
                  </p>
                )}
                {creating && can("clients.write") && (
                  <Button type="button" variant="ghost" size="sm" onClick={() => setClientDialog(true)}>
                    <Plus aria-hidden /> Add a client
                  </Button>
                )}
              </Field>
              <Field label="Booking (optional)" htmlFor="inv-order">
                <NativeSelect id="inv-order" {...form.register("order_id")}>
                  <option value="">Not linked to a booking</option>
                  {(bookings.data?.items ?? []).map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.title}
                    </option>
                  ))}
                </NativeSelect>
                {creating && booking.data ? (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="text-burgundy mt-1 -ml-2"
                    onClick={() => booking.data && fillFromBooking(booking.data)}
                  >
                    <Sparkles data-icon="inline-start" aria-hidden />
                    Fill from booking
                  </Button>
                ) : null}
              </Field>
              <Field label="Invoice date" required htmlFor="inv-date">
                <Controller
                  control={form.control}
                  name={"issue_date"}
                  render={({ field, fieldState }) => (
                    <DatePicker
                      id="inv-date"
                      value={field.value}
                      onChange={field.onChange}
                      onBlur={field.onBlur}
                      invalid={!!fieldState.error}
                    />
                  )}
                />
              </Field>
              <Field label="Due date" htmlFor="inv-due" error={errors.due_date?.message}>
                <Controller
                  control={form.control}
                  name={"due_date"}
                  render={({ field, fieldState }) => (
                    <DatePicker
                      id="inv-due"
                      value={field.value}
                      onChange={field.onChange}
                      onBlur={field.onBlur}
                      invalid={!!fieldState.error}
                    />
                  )}
                />
              </Field>
            </div>
          </FormSection>

          <FormSection
            title={gst ? "Letterhead and GST" : "Letterhead and tax"}
            description={
              gst
                ? "The business the invoice is from and how GST is worked out."
                : "The business the invoice is from and whether sales tax is added."
            }
          >
            <Field
              label="Letterhead"
              htmlFor="inv-profile"
              hint={invoice ? "A revision keeps the original letterhead." : undefined}
            >
              <NativeSelect
                id="inv-profile"
                disabled={Boolean(invoice)}
                {...form.register("business_profile_id")}
              >
                {(profiles.data ?? []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                    {p.gstin ? ` (GSTIN ${p.gstin})` : ""}
                  </option>
                ))}
              </NativeSelect>
            </Field>
            {needsLetterheadState && profile ? (
              <LetterheadStateFix profile={profile} states={states.data ?? []} />
            ) : null}
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={gst ? "GST" : "Sales tax"} htmlFor="inv-tax">
                <NativeSelect id="inv-tax" {...form.register("tax_mode")}>
                  <option value="exclusive">
                    {gst ? "Add GST to these prices" : "Add tax to these prices"}
                  </option>
                  <option value="inclusive">
                    {gst ? "Prices already include GST" : "Prices already include tax"}
                  </option>
                  <option value="none">{gst ? "No GST" : "No tax"}</option>
                </NativeSelect>
              </Field>
              {gst ? (
                <Field
                  label="Client's state (place of supply)"
                  htmlFor="inv-place"
                  hint={
                    profile?.state_code
                      ? `Your state is ${stateName(profile.state_code)}. Same state: CGST + SGST. Another state: IGST.`
                      : "Compared with your state on the letterhead: same state CGST + SGST, another state IGST."
                  }
                >
                  <NativeSelect id="inv-place" {...form.register("place_of_supply")}>
                    <option value="">Same as my state</option>
                    {(states.data ?? []).map((s) => (
                      <option key={s.code} value={s.code}>
                        {s.name}
                      </option>
                    ))}
                  </NativeSelect>
                </Field>
              ) : null}
            </div>
          </FormSection>

          <FormSection
            title="Line items"
            description="Add each service or product you’re charging for."
            className="md:grid-cols-1"
          >
            <div className="space-y-3">
              <div
                aria-hidden
                className={cn(
                  "text-ink-soft hidden gap-2 text-sm font-medium xl:grid",
                  gst ? LINE_GRID : LINE_GRID_PLAIN,
                )}
              >
                <span>Description</span>
                {gst ? <span>SAC</span> : null}
                <span>Qty</span>
                <span className="text-right">Price ({symbol})</span>
                <span>{gst ? "GST rate" : "Tax %"}</span>
                <span />
              </div>
              <ul className="divide-line divide-y xl:space-y-2 xl:divide-y-0">
                {lines.fields.map((field, i) => (
                  <li
                    key={field.id}
                    onKeyDown={(e) => nextLine(e, i)}
                    className={cn(
                      "grid grid-cols-2 items-start gap-2 py-3 first:pt-0 xl:py-0",
                      gst ? LINE_GRID : LINE_GRID_PLAIN,
                    )}
                  >
                    <div className="col-span-2 space-y-1.5 xl:col-span-1 xl:space-y-0">
                      <Label htmlFor={`line-${i}-desc`} className="xl:sr-only">
                        Description
                      </Label>
                      <Input
                        id={`line-${i}-desc`}
                        enterKeyHint="next"
                        {...form.register(`lines.${i}.description`)}
                      />
                      <FieldError message={errors.lines?.[i]?.description?.message} />
                      {lineAmount(i) !== null && Number(values.lines?.[i]?.quantity) > 1 ? (
                        <p className="text-ink-muted text-caption pt-1 tabular-nums">
                          {Math.trunc(Number(values.lines?.[i]?.quantity))} x{" "}
                          {formatPaise(rupeesToPaise(String(values.lines?.[i]?.price)) ?? 0)} ={" "}
                          {formatPaise(lineAmount(i) ?? 0)}
                        </p>
                      ) : null}
                    </div>
                    {gst ? (
                      <div className="space-y-1.5 xl:space-y-0">
                        <Label htmlFor={`line-${i}-sac`} className="xl:sr-only">
                          SAC
                        </Label>
                        <Input
                          id={`line-${i}-sac`}
                          inputMode="numeric"
                          {...form.register(`lines.${i}.sac_code`)}
                        />
                        <FieldError message={errors.lines?.[i]?.sac_code?.message} />
                      </div>
                    ) : null}
                    <div className="space-y-1.5 xl:space-y-0">
                      <Label htmlFor={`line-${i}-qty`} className="xl:sr-only">
                        Qty
                      </Label>
                      <Input
                        id={`line-${i}-qty`}
                        type="number"
                        min={1}
                        className="tabular-nums"
                        {...form.register(`lines.${i}.quantity`)}
                      />
                      <FieldError message={errors.lines?.[i]?.quantity?.message} />
                    </div>
                    <div className="space-y-1.5 xl:space-y-0">
                      <Label htmlFor={`line-${i}-price`} className="xl:sr-only">
                        Price ({symbol})
                      </Label>
                      <Input
                        id={`line-${i}-price`}
                        inputMode="decimal"
                        className="text-right tabular-nums"
                        {...form.register(`lines.${i}.price`)}
                      />
                      <FieldError message={errors.lines?.[i]?.price?.message} />
                    </div>
                    <div className="space-y-1.5 xl:space-y-0">
                      <Label htmlFor={`line-${i}-gst`} className="xl:sr-only">
                        {gst ? "GST rate" : "Tax %"}
                      </Label>
                      {gst ? (
                        <NativeSelect
                          id={`line-${i}-gst`}
                          disabled={values.tax_mode === "none"}
                          {...form.register(`lines.${i}.gst_rate`)}
                        >
                          {RATES.map((r) => (
                            <option key={r} value={r}>
                              {r}%
                            </option>
                          ))}
                        </NativeSelect>
                      ) : (
                        <Input
                          id={`line-${i}-gst`}
                          type="number"
                          inputMode="decimal"
                          min={0}
                          max={30}
                          step={0.01}
                          className="tabular-nums"
                          disabled={values.tax_mode === "none"}
                          {...form.register(`lines.${i}.gst_rate`)}
                        />
                      )}
                      <FieldError message={errors.lines?.[i]?.gst_rate?.message} />
                    </div>
                    <div className="flex items-center self-end xl:h-10 xl:self-start">
                      <RowActions
                        label={`More actions for item ${i + 1}`}
                        actions={[
                          { label: "Move up", hidden: i === 0, onSelect: () => lines.move(i, i - 1) },
                          {
                            label: "Move down",
                            hidden: i === lines.fields.length - 1,
                            onSelect: () => lines.move(i, i + 1),
                          },
                          {
                            label: "Duplicate",
                            onSelect: () => lines.insert(i + 1, { ...form.getValues(`lines.${i}`) }),
                          },
                        ]}
                      />
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        className="text-ink-soft"
                        aria-label={`Remove item ${i + 1}`}
                        disabled={lines.fields.length === 1}
                        onClick={() => lines.remove(i)}
                      >
                        <Trash2 className="size-4" />
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
              <Button type="button" variant="outline" size="sm" onClick={newLine}>
                <Plus aria-hidden /> Add item
              </Button>
            </div>
            <dl className="bg-surface-sunken ml-auto grid max-w-xs grid-cols-[1fr_auto] gap-x-8 gap-y-1 rounded-lg p-4 text-sm">
              <dt className="text-ink-soft">Taxable value</dt>
              <dd className="text-right tabular-nums">{formatPaise(totals.taxable)}</dd>
              {values.tax_mode !== "none" &&
                (totals.igst || !gst ? (
                  <>
                    <dt className="text-ink-soft">{gst ? "IGST" : "Tax"}</dt>
                    <dd className="text-right tabular-nums">{formatPaise(totals.igst)}</dd>
                  </>
                ) : (
                  <>
                    <dt className="text-ink-soft">CGST + SGST</dt>
                    <dd className="text-right tabular-nums">{formatPaise(totals.tax)}</dd>
                  </>
                ))}
              <dt className="text-ink border-line mt-1 self-end border-t pt-2 font-semibold">Total</dt>
              <dd className="text-ink font-display border-line mt-1 border-t pt-1 text-right text-xl font-semibold tabular-nums">
                {formatPaise(totals.total)}
              </dd>
            </dl>
          </FormSection>

          {creating && values.client_id ? (
            <FormSection
              title="Payments already received"
              description="Advances and part payments not yet on an invoice. Ticked ones count towards this invoice."
              className={received.data && eligible.length === 0 ? "hidden sm:grid" : undefined}
            >
              {received.isPending ? <p className="text-ink-soft text-sm">Checking payments…</p> : null}
              {received.data && eligible.length === 0 ? (
                <p className="text-ink-soft text-sm">
                  Nothing received {values.order_id ? "for this booking" : "from this client"} that isn&apos;t
                  on an invoice yet. You can record a payment after saving.
                </p>
              ) : null}
              {eligible.length > 0 ? (
                <>
                  <ul
                    className="border-line divide-line divide-y rounded-xl border"
                    aria-label="Payments received"
                  >
                    {eligible.map((p) => {
                      const id = `apply-${p.id}`;
                      const on = applied.has(p.id);
                      return (
                        <li key={p.id}>
                          <label
                            htmlFor={id}
                            className={cn(
                              "flex cursor-pointer items-center gap-3 px-4 py-3",
                              on ? "bg-champagne-subtle" : "hover:bg-paper",
                            )}
                          >
                            <Checkbox
                              id={id}
                              checked={on}
                              onCheckedChange={(checked) => {
                                const next = new Set(applied);
                                if (checked === true) next.add(p.id);
                                else next.delete(p.id);
                                form.setValue("apply_payment_ids", [...next]);
                              }}
                            />
                            <span className="min-w-0 flex-1 text-sm">
                              <span className="text-ink font-medium">Receipt {p.receipt_number}</span>
                              <span className="text-ink-soft">
                                {" "}
                                {formatDate(p.paid_on)}, {METHOD_LABELS[p.method]}
                                {p.notes ? `, ${p.notes}` : ""}
                              </span>
                            </span>
                            <span className="text-ink text-sm font-medium tabular-nums">
                              {formatPaise(p.amount_paise)}
                            </span>
                          </label>
                        </li>
                      );
                    })}
                  </ul>
                  <dl className="grid grid-cols-[1fr_auto] gap-x-6 gap-y-1 text-sm">
                    <dt className="text-ink-soft">Already received</dt>
                    <dd className="text-ink text-right tabular-nums">{formatPaise(appliedPaise)}</dd>
                    <dt className="text-ink font-medium">Balance due after saving</dt>
                    <dd
                      className={cn(
                        "text-right font-medium tabular-nums",
                        appliedPaise > totals.total ? "text-danger" : "text-ink",
                      )}
                    >
                      {formatPaise(totals.total - appliedPaise)}
                    </dd>
                  </dl>
                </>
              ) : null}
            </FormSection>
          ) : null}

          <FormSection title="Notes">
            <details open={values.notes || errors.notes ? true : undefined} className="space-y-3">
              <summary className="cursor-pointer text-sm font-medium">
                Add payment instructions or a message
              </summary>
              <Field label="Notes printed on the invoice" htmlFor="inv-notes" error={errors.notes?.message}>
                <Textarea id="inv-notes" rows={3} {...form.register("notes")} />
              </Field>
            </details>
          </FormSection>
        </FormSections>
        <FormActions className="bg-surface border-line shadow-card sticky bottom-[calc(4.5rem+env(safe-area-inset-bottom))] z-10 mt-2 rounded-xl border p-2 sm:static sm:border-0 sm:p-0 sm:shadow-none">
          <span aria-label="Invoice total" className="mr-auto font-semibold tabular-nums">
            {formatPaise(totals.total)}
          </span>
          <InvoicePreviewSheet {...previewProps} />
          <Button
            type="button"
            variant="outline"
            className="hidden sm:inline-flex"
            onClick={() => router.back()}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            state={form.formState.isSubmitting ? "pending" : "idle"}
            disabled={form.formState.isSubmitting || quoteImportPending || quoteImportError}
          >
            {form.formState.isSubmitting ? "Saving…" : invoice ? "Save revision" : "Create invoice"}
          </Button>
        </FormActions>
      </form>
    </>
  );
}

/**
 * Shown when the chosen letterhead has no state: GST can't be worked out without the studio's own
 * state, so it can be saved to the letterhead right here instead of in Billing settings.
 */
function LetterheadStateFix({ profile, states }: { profile: S["ProfileOut"]; states: S["StateOut"][] }) {
  const qc = useQueryClient();
  const router = useRouter();
  const [code, setCode] = useState("");
  const [saving, setSaving] = useState(false);

  async function save() {
    setSaving(true);
    try {
      await call(
        api.PUT("/api/v1/billing/profiles/{profile_id}", {
          params: { path: { profile_id: profile.id } },
          // Send the whole letterhead back so nothing else on it is reset.
          body: {
            ...profile,
            state_code: code,
            default_gst_rate: profile.default_gst_rate as S["ProfileIn"]["default_gst_rate"],
          },
        }),
      );
      await qc.invalidateQueries({ queryKey: billingKeys.profiles });
      toast.success(`State saved to the letterhead "${profile.name}"`);
      router.refresh(); // the letterhead reminder reads this from the signed-in studio
    } catch (e) {
      showError(e, "Couldn't save the state.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div role="alert" className="border-warning/40 bg-warning-subtle space-y-3 rounded-lg border px-4 py-3">
      <p className="text-warning text-sm">
        <span className="font-semibold">Your letterhead &ldquo;{profile.name}&rdquo; has no state yet.</span>{" "}
        GST needs your studio&apos;s state. This is your own state, not the client&apos;s.
      </p>
      <div className="flex flex-wrap items-end gap-2">
        <div className="min-w-56 flex-1 space-y-1.5">
          <label htmlFor="letterhead-state" className="text-ink block text-sm font-medium">
            Your studio&apos;s state
          </label>
          <NativeSelect id="letterhead-state" value={code} onChange={(e) => setCode(e.target.value)}>
            <option value="">Choose a state</option>
            {states.map((s) => (
              <option key={s.code} value={s.code}>
                {s.name}
              </option>
            ))}
          </NativeSelect>
        </div>
        <Button type="button" disabled={!code || saving} onClick={save}>
          {saving ? "Saving…" : "Save to letterhead"}
        </Button>
      </div>
    </div>
  );
}
