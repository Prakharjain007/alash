"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import { useRouter } from "next/navigation";

import { ProofPicker } from "@/components/shared/proof-picker";
import { FileDrop } from "@/components/shared/file-drop";
import { Field } from "@/components/shared/form-layout";
import { AiFillButton } from "@/components/shared/ai-fill";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { DatePicker } from "@/components/shared/date-picker";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { useBookings, useClients, useCrew, useMembers, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { useFormDraft } from "@/lib/form-draft";
import { ApiError, call } from "@/lib/api/errors";
import { formatPaise, paiseToRupeesInput, rupeesToPaise, toIsoDate } from "@/lib/format";
import { PhoneInput } from "@/components/shared/phone-input";
import { optionalMobile, toLocalMobile } from "@/lib/phone";
import { useRegion } from "@/lib/region";

import {
  billingKeys,
  CATEGORY_LABELS,
  categoryFields,
  categoryValue,
  METHOD_LABELS,
  quoteFileError,
  QUOTE_FILE_ACCEPT,
  uploadQuotationFile,
  useInvoices,
  useRecordPayment,
  useRefreshBilling,
  useExpenseCategories,
  useStates,
  useSuppliers,
} from "./api";
import { SignatureUpload } from "./signature-upload";

const amount = z.string().refine((v) => (rupeesToPaise(v) ?? 0) > 0, "Enter an amount in rupees");
const METHODS = Object.keys(METHOD_LABELS) as S["PaymentMethod"][];

function errorText(e: unknown, fallback: string): string {
  if (e instanceof ApiError) return Object.values(e.fieldErrors())[0] ?? e.message;
  return fallback;
}

type Props = { open: boolean; onOpenChange: (open: boolean) => void };

// --- record payment -------------------------------------------------------------------------

const paymentSchema = z.object({
  client_id: z.string(),
  // "auto" means the client's only open booking (if they have exactly one).
  order_id: z.string(),
  invoice_id: z.string(),
  amount,
  method: z.enum(["cash", "upi", "bank_transfer", "card", "cheque", "other"]),
  paid_on: z.string().min(1, "Pick a date"),
  reference: z.string().max(120),
  notes: z.string().max(500),
});

type PaymentContext = { clientId?: string; orderId?: string; invoiceId?: string; suggestedPaise?: number };

function PaymentForm({ onOpenChange, context }: Props & { context: PaymentContext }) {
  const { symbol } = useRegion();
  const record = useRecordPayment();
  const needsClient = !context.clientId && !context.orderId && !context.invoiceId;
  const clients = useClients("", 0, 100);
  const [error, setError] = useState<string | null>(null);
  // One id per open form: a double tap or a retry after a dropped connection gives one receipt.
  const [submissionKey] = useState(() => crypto.randomUUID());
  const [proof, setProof] = useState<string | null>(null);
  const form = useForm<z.infer<typeof paymentSchema>>({
    resolver: zodResolver(paymentSchema),
    defaultValues: {
      client_id: context.clientId ?? "",
      order_id: context.orderId ?? "auto",
      invoice_id: context.invoiceId ?? "",
      amount: context.suggestedPaise ? paiseToRupeesInput(context.suggestedPaise) : "",
      method: "upi",
      paid_on: toIsoDate(new Date()),
      reference: "",
      notes: "",
    },
  });
  const draft = useFormDraft(
    `payment:${context.invoiceId ?? context.orderId ?? context.clientId ?? "new"}`,
    form,
  );
  const onSubmit = form.handleSubmit(async (v) => {
    if (needsClient && !v.client_id)
      return form.setError("client_id", { message: "Choose the client who paid" });
    setError(null);
    try {
      const p = await record.mutateAsync({
        client_id: v.client_id || null,
        order_id: context.orderId ?? (bookingFor(v.order_id) || null),
        invoice_id: context.invoiceId ?? (v.invoice_id || null),
        amount_paise: rupeesToPaise(v.amount) ?? 0,
        method: v.method,
        paid_on: v.paid_on,
        reference: v.reference.trim() || null,
        notes: v.notes.trim() || null,
        submission_key: submissionKey,
        proof_image: proof,
      });
      toast.success(`Payment recorded. Receipt ${p.receipt_number}`);
      draft.saved();
      onOpenChange(false);
    } catch (e) {
      setError(errorText(e, "Couldn't record the payment."));
    }
  });
  const errors = form.formState.errors;
  const chosenClient = useWatch({ control: form.control, name: "client_id" });
  const chosenOrder = useWatch({ control: form.control, name: "order_id" });
  // Paid from the Billing page or the client's account: say which booking it is for, so the
  // booking's received and balance include it.
  const canPickBooking = !context.orderId && !context.invoiceId && Boolean(chosenClient);
  const clientBookings = useBookings({ q: "", offset: 0, client_id: chosenClient || undefined });
  const openBookings = canPickBooking
    ? (clientBookings.data?.items ?? []).filter((b) => b.status !== "cancelled" && b.status !== "declined")
    : [];
  function bookingFor(choice: string) {
    if (choice !== "auto") return choice;
    return openBookings.length === 1 ? openBookings[0].id : "";
  }
  const chosenInvoice = useWatch({ control: form.control, name: "invoice_id" });
  const canPickInvoice = !context.invoiceId && Boolean(context.orderId || chosenClient);
  const invoices = useInvoices(
    {
      client_id: context.orderId ? undefined : chosenClient || undefined,
      order_id: context.orderId,
      limit: 100,
    },
    canPickInvoice,
  );
  const openInvoices = (invoices.data?.items ?? []).filter(
    (i) => i.status === "issued" && i.paid_paise + i.credited_paise < i.total_paise,
  );
  function pickInvoice(id: string) {
    form.setValue("invoice_id", id);
    const inv = openInvoices.find((i) => i.id === id);
    if (inv)
      form.setValue("amount", paiseToRupeesInput(inv.total_paise - inv.credited_paise - inv.paid_paise));
    if (inv?.order_id) form.setValue("order_id", inv.order_id);
  }
  return (
    <>
      <DialogHeader>
        <div className="flex flex-wrap items-center justify-between gap-2 pr-8">
          <DialogTitle>Record payment</DialogTitle>
          <AiFillButton
            kind="payment"
            onDraft={(d) => {
              const p = d.payment;
              if (!p) return;
              if (p.amount_rupees) form.setValue("amount", String(p.amount_rupees));
              if (p.paid_on) form.setValue("paid_on", p.paid_on);
              if (p.method) form.setValue("method", p.method);
              if (p.reference) form.setValue("reference", p.reference);
            }}
          />
        </div>
        <DialogDescription>
          {context.invoiceId
            ? "Counts towards this invoice. A receipt number is assigned when you save."
            : "A receipt number is assigned when you save."}
        </DialogDescription>
      </DialogHeader>
      <form id="payment-form" noValidate className="space-y-4" onSubmit={onSubmit}>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        {needsClient ? (
          <Field label="Client" required htmlFor="pay-client" error={errors.client_id?.message}>
            <NativeSelect id="pay-client" {...form.register("client_id")}>
              <option value="">Choose a client</option>
              {(clients.data?.items ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name}
                </option>
              ))}
            </NativeSelect>
          </Field>
        ) : null}
        {canPickBooking ? (
          <Field
            label="For booking"
            htmlFor="pay-order"
            hint={
              openBookings.length
                ? "Counts towards the booking's received amount and balance."
                : "This client has no open bookings. The payment is recorded on their account."
            }
          >
            <NativeSelect
              id="pay-order"
              value={bookingFor(chosenOrder)}
              onChange={(e) => form.setValue("order_id", e.target.value)}
              disabled={openBookings.length === 0}
            >
              <option value="">Not for a booking</option>
              {openBookings.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.title}
                </option>
              ))}
            </NativeSelect>
          </Field>
        ) : null}
        {canPickInvoice ? (
          <Field
            label="Against invoice"
            htmlFor="pay-invoice"
            hint={
              openInvoices.length
                ? "Choosing an invoice fills in its balance and marks it paid or part paid."
                : "No unpaid invoices for this client. The payment is recorded on their account."
            }
          >
            <NativeSelect
              id="pay-invoice"
              value={chosenInvoice}
              onChange={(e) => pickInvoice(e.target.value)}
              disabled={openInvoices.length === 0}
            >
              <option value="">Not against an invoice</option>
              {openInvoices.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.number}: {formatPaise(i.total_paise - i.credited_paise - i.paid_paise)} due
                </option>
              ))}
            </NativeSelect>
          </Field>
        ) : null}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={`Amount (${symbol})`} required htmlFor="pay-amount" error={errors.amount?.message}>
            <Input id="pay-amount" inputMode="decimal" {...form.register("amount")} />
          </Field>
          <Field label="Received on" required htmlFor="pay-date" error={errors.paid_on?.message}>
            <Controller
              control={form.control}
              name={"paid_on"}
              render={({ field, fieldState }) => (
                <DatePicker
                  id="pay-date"
                  value={field.value}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                  invalid={!!fieldState.error}
                />
              )}
            />
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Method" htmlFor="pay-method">
            <NativeSelect id="pay-method" {...form.register("method")}>
              {METHODS.map((m) => (
                <option key={m} value={m}>
                  {METHOD_LABELS[m]}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Reference (UTR, cheque no.)" htmlFor="pay-ref">
            <Input id="pay-ref" {...form.register("reference")} />
          </Field>
        </div>
        <Field label="Notes" htmlFor="pay-notes">
          <Input id="pay-notes" {...form.register("notes")} />
        </Field>
        <ProofPicker value={proof} onChange={setProof} disabled={form.formState.isSubmitting} />
      </form>
      <DialogFooter>
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            draft.discard();
            onOpenChange(false);
          }}
        >
          Cancel
        </Button>
        <Button
          type="submit"
          form="payment-form"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Saving…" : "Record payment"}
        </Button>
      </DialogFooter>
    </>
  );
}

export function PaymentDialog(props: Props & { context: PaymentContext }) {
  return (
    <Dialog open={props.open} onOpenChange={props.onOpenChange}>
      <DialogContent className="sm:max-w-lg">{props.open ? <PaymentForm {...props} /> : null}</DialogContent>
    </Dialog>
  );
}

// --- expenses -------------------------------------------------------------------------------

const expenseSchema = z.object({
  category: z.string().min(1),
  amount,
  spent_on: z.string().min(1, "Pick a date"),
  paid_to: z.string().max(120),
  crew_member_id: z.string(),
  membership_id: z.string(),
  method: z.enum(["cash", "upi", "bank_transfer", "card", "cheque", "other"]),
  notes: z.string().max(500),
  supplier_id: z.string(),
  gst: z.string().refine((v) => v === "" || rupeesToPaise(v) !== null, "Enter the GST amount, e.g. 1800"),
  bill_number: z.string().max(40),
});

/** Prefills a crew payout: the crew member and what is still owed to them. */
export type CrewPay = { crewMemberId: string; amountPaise: number };

function ExpenseForm({
  onOpenChange,
  expense,
  orderId,
  crewPay,
}: Props & { expense?: S["ExpenseOut"]; orderId?: string; crewPay?: CrewPay }) {
  const { symbol, gst: gstRegion } = useRegion();
  const refresh = useRefreshBilling();
  const suppliers = useSuppliers();
  const crew = useCrew(true);
  const members = useMembers();
  const ownCategories = useExpenseCategories();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof expenseSchema>>({
    resolver: zodResolver(expenseSchema),
    defaultValues: {
      category: expense ? categoryValue(expense) : crewPay ? "crew" : "travel",
      amount: paiseToRupeesInput(
        expense?.amount_paise ?? (crewPay && crewPay.amountPaise > 0 ? crewPay.amountPaise : undefined),
      ),
      spent_on: expense?.spent_on ?? toIsoDate(new Date()),
      paid_to: expense?.paid_to ?? "",
      crew_member_id: expense?.crew_member_id ?? crewPay?.crewMemberId ?? "",
      membership_id: expense?.membership_id ?? "",
      method: expense?.method ?? "cash",
      notes: expense?.notes ?? "",
      supplier_id: expense?.supplier_id ?? "",
      gst: expense?.gst_paise ? paiseToRupeesInput(expense.gst_paise) : "",
      bill_number: expense?.bill_number ?? "",
    },
  });
  const draft = useFormDraft(
    `expense:${expense?.id ?? orderId ?? (crewPay ? `crew-${crewPay.crewMemberId}` : "new")}`,
    form,
  );
  const category = useWatch({ control: form.control, name: "category" });
  const onSubmit = form.handleSubmit(async (v) => {
    setError(null);
    const body: S["ExpenseIn"] = {
      order_id: expense ? expense.order_id : (orderId ?? null),
      ...categoryFields(v.category),
      amount_paise: rupeesToPaise(v.amount) ?? 0,
      spent_on: v.spent_on,
      paid_to: v.paid_to.trim() || null,
      crew_member_id: v.category === "crew" && v.crew_member_id ? v.crew_member_id : null,
      membership_id: v.category === "team" && v.membership_id ? v.membership_id : null,
      method: v.method,
      notes: v.notes.trim() || null,
      supplier_id: v.category !== "crew" && v.category !== "team" && v.supplier_id ? v.supplier_id : null,
      gst_paise: rupeesToPaise(v.gst) ?? 0,
      bill_number: v.bill_number.trim() || null,
    };
    try {
      if (expense) {
        await call(
          api.PUT("/api/v1/billing/expenses/{expense_id}", {
            params: { path: { expense_id: expense.id } },
            body,
          }),
        );
      } else {
        await call(api.POST("/api/v1/billing/expenses", { body }));
      }
      refresh();
      toast.success(expense ? "Expense updated" : "Expense added");
      draft.saved();
      onOpenChange(false);
    } catch (e) {
      setError(errorText(e, "Couldn't save the expense."));
    }
  });
  const errors = form.formState.errors;
  return (
    <>
      <DialogHeader>
        <div className="flex flex-wrap items-center justify-between gap-2 pr-8">
          <DialogTitle>{expense ? "Edit expense" : "Add expense"}</DialogTitle>
          <AiFillButton
            kind="expense"
            onDraft={(d) => {
              const x = d.expense;
              if (!x) return;
              if (x.category) form.setValue("category", x.category);
              if (x.amount_rupees) form.setValue("amount", String(x.amount_rupees));
              if (x.gst_rupees) form.setValue("gst", String(x.gst_rupees));
              if (x.spent_on) form.setValue("spent_on", x.spent_on);
              if (x.bill_number) form.setValue("bill_number", x.bill_number);
              if (x.notes) form.setValue("notes", x.notes);
              if (x.paid_to) {
                const match = (suppliers.data ?? []).find(
                  (s) =>
                    s.name.toLowerCase() === x.paid_to!.toLowerCase() ||
                    (x.supplier_gstin && s.gstin === x.supplier_gstin),
                );
                if (match) form.setValue("supplier_id", match.id);
                else form.setValue("paid_to", x.paid_to);
              }
            }}
          />
        </div>
        <DialogDescription>
          {orderId || expense?.order_id
            ? "Counted against this booking."
            : "A studio cost not tied to one booking."}
        </DialogDescription>
      </DialogHeader>
      <form id="expense-form" noValidate className="space-y-4" onSubmit={onSubmit}>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Category" required htmlFor="exp-category">
            <NativeSelect id="exp-category" {...form.register("category")}>
              {Object.entries(CATEGORY_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
              {(ownCategories.data ?? []).map((c) => (
                <option key={c.id} value={`custom:${c.id}`}>
                  {c.name}
                </option>
              ))}
              {expense?.custom_category_id &&
              !(ownCategories.data ?? []).some((c) => c.id === expense.custom_category_id) ? (
                <option value={`custom:${expense.custom_category_id}`}>
                  {expense.custom_category_name ?? "Other"}
                </option>
              ) : null}
            </NativeSelect>
          </Field>
          <Field label={`Amount (${symbol})`} required htmlFor="exp-amount" error={errors.amount?.message}>
            <Input id="exp-amount" inputMode="decimal" {...form.register("amount")} />
          </Field>
        </div>
        {category === "crew" ? (
          <Field label="Crew member" htmlFor="exp-crew">
            <NativeSelect id="exp-crew" {...form.register("crew_member_id")}>
              <option value="">Choose</option>
              {(crew.data ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.role})
                </option>
              ))}
            </NativeSelect>
          </Field>
        ) : category === "team" ? (
          <Field label="Team member" htmlFor="exp-member">
            <NativeSelect id="exp-member" {...form.register("membership_id")}>
              <option value="">Choose</option>
              {(members.data ?? []).map((m) => (
                <option key={m.id} value={m.id}>
                  {m.full_name ?? m.email}
                </option>
              ))}
            </NativeSelect>
          </Field>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label="Supplier"
              htmlFor="exp-supplier"
              hint={suppliers.data?.length ? undefined : "Add suppliers in Billing, Suppliers"}
            >
              <NativeSelect id="exp-supplier" {...form.register("supplier_id")}>
                <option value="">None</option>
                {(suppliers.data ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </NativeSelect>
            </Field>
            <Field label="Paid to" htmlFor="exp-paid-to" hint="If not a saved supplier">
              <Input id="exp-paid-to" {...form.register("paid_to")} />
            </Field>
          </div>
        )}
        {gstRegion && category !== "crew" && category !== "team" ? (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label={`GST on the bill (${symbol})`}
              htmlFor="exp-gst"
              hint="Part of the amount; counts as input tax when the supplier has a GSTIN"
              error={errors.gst?.message}
            >
              <Input id="exp-gst" inputMode="decimal" {...form.register("gst")} />
            </Field>
            <Field label="Bill number" htmlFor="exp-bill">
              <Input id="exp-bill" {...form.register("bill_number")} />
            </Field>
          </div>
        ) : null}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Date" required htmlFor="exp-date">
            <Controller
              control={form.control}
              name={"spent_on"}
              render={({ field, fieldState }) => (
                <DatePicker
                  id="exp-date"
                  value={field.value}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                  invalid={!!fieldState.error}
                />
              )}
            />
          </Field>
          <Field label="Paid by" htmlFor="exp-method">
            <NativeSelect id="exp-method" {...form.register("method")}>
              {METHODS.map((m) => (
                <option key={m} value={m}>
                  {METHOD_LABELS[m]}
                </option>
              ))}
            </NativeSelect>
          </Field>
        </div>
        <Field label="Notes" htmlFor="exp-notes">
          <Input id="exp-notes" {...form.register("notes")} />
        </Field>
      </form>
      <DialogFooter>
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            draft.discard();
            onOpenChange(false);
          }}
        >
          Cancel
        </Button>
        <Button
          type="submit"
          form="expense-form"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Saving…" : expense ? "Save changes" : "Add expense"}
        </Button>
      </DialogFooter>
    </>
  );
}

export function ExpenseDialog(
  props: Props & { expense?: S["ExpenseOut"]; orderId?: string; crewPay?: CrewPay },
) {
  return (
    <Dialog open={props.open} onOpenChange={props.onOpenChange}>
      <DialogContent className="sm:max-w-lg">{props.open ? <ExpenseForm {...props} /> : null}</DialogContent>
    </Dialog>
  );
}

// --- quotations -----------------------------------------------------------------------------

const quoteSchema = z.object({
  client_id: z.string(),
  title: z.string().trim().max(160),
  amount: z.string().refine((v) => v.trim() === "" || rupeesToPaise(v) !== null, "Enter an amount in rupees"),
  note: z.string().max(300),
});

function QuotationForm({
  onOpenChange,
  quotation,
  clientId,
  orderId,
}: Props & { quotation?: S["QuotationOut"]; clientId?: string; orderId?: string }) {
  const { symbol } = useRegion();
  const refresh = useRefreshBilling();
  const clients = useClients("", 0, 100);
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof quoteSchema>>({
    resolver: zodResolver(quoteSchema),
    defaultValues: {
      client_id: clientId ?? "",
      title: "",
      amount: paiseToRupeesInput(quotation?.amount_paise),
      note: "",
    },
  });
  const draft = useFormDraft(`quotation:${quotation?.id ?? orderId ?? clientId ?? "new"}`, form);
  const onSubmit = form.handleSubmit(async (v) => {
    setError(null);
    if (!file) return setError("Choose the quotation file.");
    const bad = quoteFileError(file);
    if (bad) return setError(bad);
    if (!quotation && !v.client_id) return form.setError("client_id", { message: "Choose a client" });
    if (!quotation && v.title.length < 2)
      return form.setError("title", { message: "Give the quotation a name" });
    try {
      const key = await uploadQuotationFile(file);
      const amountPaise = v.amount.trim() ? rupeesToPaise(v.amount) : null;
      if (quotation) {
        await call(
          api.POST("/api/v1/billing/quotations/{quotation_id}/versions", {
            params: { path: { quotation_id: quotation.id } },
            body: { key, note: v.note.trim() || null, amount_paise: amountPaise },
          }),
        );
        toast.success(`Version ${quotation.current_version + 1} uploaded. The share link now shows it.`);
      } else {
        await call(
          api.POST("/api/v1/billing/quotations", {
            body: {
              client_id: v.client_id,
              order_id: orderId ?? null,
              title: v.title,
              key,
              amount_paise: amountPaise,
              note: v.note.trim() || null,
            },
          }),
        );
        toast.success("Quotation uploaded");
      }
      refresh();
      draft.saved();
      onOpenChange(false);
    } catch (e) {
      setError(errorText(e, "The upload didn't finish. Try again."));
    }
  });
  return (
    <>
      <DialogHeader>
        <DialogTitle>{quotation ? `Upload a revised ${quotation.title}` : "Upload quotation"}</DialogTitle>
        <DialogDescription>
          {quotation
            ? "The share link shows the new version. Earlier versions stay in the history."
            : "A PDF, JPG or PNG under 10 MB. You can share a link to it and upload revisions later."}
        </DialogDescription>
      </DialogHeader>
      <form id="quote-form" noValidate className="space-y-4" onSubmit={onSubmit}>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        {!quotation && !clientId ? (
          <Field label="Client" required htmlFor="q-client" error={form.formState.errors.client_id?.message}>
            <NativeSelect id="q-client" {...form.register("client_id")}>
              <option value="">Choose a client</option>
              {(clients.data?.items ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name}
                </option>
              ))}
            </NativeSelect>
          </Field>
        ) : null}
        {!quotation ? (
          <Field label="Name" required htmlFor="q-title" error={form.formState.errors.title?.message}>
            <Input id="q-title" placeholder="e.g. Gold wedding package" {...form.register("title")} />
          </Field>
        ) : null}
        <FileDrop
          accept={QUOTE_FILE_ACCEPT}
          label={file ? file.name : "Drop the quotation here, or choose a file"}
          hint="PDF, JPG or PNG, up to 10 MB"
          onFile={(f) => {
            setError(quoteFileError(f));
            setFile(f);
          }}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <Field
            label={`Quoted amount (${symbol}, optional)`}
            htmlFor="q-amount"
            error={form.formState.errors.amount?.message}
          >
            <Input id="q-amount" inputMode="decimal" {...form.register("amount")} />
          </Field>
          <Field label={quotation ? "What changed" : "Note"} htmlFor="q-note">
            <Input id="q-note" {...form.register("note")} />
          </Field>
        </div>
      </form>
      <DialogFooter>
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            draft.discard();
            onOpenChange(false);
          }}
        >
          Cancel
        </Button>
        <Button
          type="submit"
          form="quote-form"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Uploading…" : "Upload"}
        </Button>
      </DialogFooter>
    </>
  );
}

export function QuotationDialog(
  props: Props & { quotation?: S["QuotationOut"]; clientId?: string; orderId?: string },
) {
  return (
    <Dialog open={props.open} onOpenChange={props.onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        {props.open ? <QuotationForm {...props} /> : null}
      </DialogContent>
    </Dialog>
  );
}

// --- letterheads ----------------------------------------------------------------------------

const profileSchema = z.object({
  name: z.string().trim().min(2, "Enter the business name").max(160),
  gstin: z.string().trim().toUpperCase().max(15),
  state_code: z.string(),
  address: z.string().max(400),
  phone: optionalMobile,
  email: z.union([z.literal(""), z.email("Enter a valid email")]),
  bank_details: z.string().max(400),
  upi_id: z
    .string()
    .trim()
    .refine((v) => v === "" || /^[A-Za-z0-9._-]{2,256}@[A-Za-z][A-Za-z0-9.-]{1,63}$/.test(v), {
      message: "A UPI ID looks like yourstudio@okhdfcbank",
    }),
  quote_payment_terms: z.string().max(2000, "Keep the payment policy under 2,000 characters"),
  quote_terms: z.string().max(6000, "Keep the terms under 6,000 characters"),
  invoice_prefix: z.string().regex(/^[A-Za-z0-9/\-_.]{0,20}$/, "Letters, numbers and / - _ . only"),
  next_invoice_number: z.coerce.number().int().min(1),
  receipt_prefix: z.string().regex(/^[A-Za-z0-9/\-_.]{0,20}$/, "Letters, numbers and / - _ . only"),
  next_receipt_number: z.coerce.number().int().min(1),
  quote_prefix: z.string().regex(/^[A-Za-z0-9/\-_.]{0,20}$/, "Letters, numbers and / - _ . only"),
  next_quote_number: z.coerce.number().int().min(1),
  quote_valid_days: z.coerce.number().int().min(1, "At least 1 day").max(365, "At most 365 days"),
  is_default: z.boolean(),
  default_tax_mode: z.enum(["exclusive", "inclusive", "none"]),
  // India: a GST slab from the list. US pilot: any rate up to 30% with 2 decimals (the server checks).
  default_gst_rate: z.coerce
    .number()
    .min(0, "Can't be negative")
    .max(30, "At most 30%")
    .refine((r) => Math.round(r * 100) === r * 100, "Use at most 2 decimals"),
});
type ProfileValues = z.input<typeof profileSchema>;

function ProfileForm({ onOpenChange, profile }: Props & { profile?: S["ProfileOut"] }) {
  const { gst } = useRegion();
  const qc = useQueryClient();
  const router = useRouter();
  const states = useStates();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<ProfileValues, unknown, z.output<typeof profileSchema>>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      name: profile?.name ?? "",
      gstin: profile?.gstin ?? "",
      state_code: profile?.state_code ?? "",
      address: profile?.address ?? "",
      phone: toLocalMobile(profile?.phone),
      email: profile?.email ?? "",
      bank_details: profile?.bank_details ?? "",
      upi_id: profile?.upi_id ?? "",
      quote_payment_terms: profile?.quote_payment_terms ?? "",
      quote_terms: profile?.quote_terms ?? "",
      invoice_prefix: profile?.invoice_prefix ?? "INV-",
      next_invoice_number: profile?.next_invoice_number ?? 1,
      receipt_prefix: profile?.receipt_prefix ?? "RCPT-",
      next_receipt_number: profile?.next_receipt_number ?? 1,
      quote_prefix: profile?.quote_prefix ?? "QT-",
      next_quote_number: profile?.next_quote_number ?? 1,
      quote_valid_days: profile?.quote_valid_days ?? 30,
      is_default: profile?.is_default ?? false,
      default_tax_mode: profile?.default_tax_mode ?? "none",
      default_gst_rate: profile?.default_gst_rate ?? (gst ? 18 : 0),
    },
  });
  const draft = useFormDraft(`profile:${profile?.id ?? "new"}`, form);
  const isDefault = useWatch({ control: form.control, name: "is_default" });
  const defaultTaxMode = useWatch({ control: form.control, name: "default_tax_mode" });
  const onSubmit = form.handleSubmit(async (v) => {
    setError(null);
    const body: S["ProfileIn"] = {
      ...v,
      gstin: v.gstin || null,
      state_code: v.state_code || null,
      address: v.address.trim() || null,
      phone: v.phone.trim() || null,
      email: v.email || null,
      bank_details: v.bank_details.trim() || null,
      upi_id: gst ? v.upi_id || null : null,
      quote_payment_terms: v.quote_payment_terms.trim() || null,
      quote_terms: v.quote_terms.trim() || null,
      default_gst_rate: v.default_gst_rate,
      // A new letterhead left on the default lets the server choose: GST with a GSTIN, else none.
      default_tax_mode: profile || form.formState.dirtyFields.default_tax_mode ? v.default_tax_mode : null,
    };
    try {
      if (profile) {
        await call(
          api.PUT("/api/v1/billing/profiles/{profile_id}", {
            params: { path: { profile_id: profile.id } },
            body,
          }),
        );
      } else {
        await call(api.POST("/api/v1/billing/profiles", { body }));
      }
      await qc.invalidateQueries({ queryKey: billingKeys.profiles });
      router.refresh(); // the letterhead reminder reads this from the signed-in studio
      draft.saved();
      onOpenChange(false);
    } catch (e) {
      setError(errorText(e, "Couldn't save the letterhead."));
    }
  });
  const errors = form.formState.errors;
  return (
    <>
      <DialogHeader>
        <DialogTitle>{profile ? `Edit ${profile.name}` : "Add letterhead"}</DialogTitle>
        <DialogDescription>
          {gst
            ? "The business name, GST details and numbering printed on invoices and receipts."
            : "The business name, tax and numbering printed on invoices and receipts."}
        </DialogDescription>
      </DialogHeader>
      <form id="profile-form" noValidate className="space-y-4" onSubmit={onSubmit}>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <Field label="Business name" required htmlFor="pf-name" error={errors.name?.message}>
          <Input id="pf-name" {...form.register("name")} />
        </Field>
        {gst ? (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="State" required htmlFor="pf-state">
              <NativeSelect id="pf-state" {...form.register("state_code")}>
                <option value="">Choose a state</option>
                {(states.data ?? []).map((s) => (
                  <option key={s.code} value={s.code}>
                    {s.name}
                  </option>
                ))}
              </NativeSelect>
            </Field>
            <Field label="GSTIN (optional)" htmlFor="pf-gstin" error={errors.gstin?.message}>
              <Input id="pf-gstin" className="uppercase" {...form.register("gstin")} />
            </Field>
          </div>
        ) : null}
        <Field label="Address" htmlFor="pf-address">
          <Input id="pf-address" {...form.register("address")} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Mobile" htmlFor="pf-phone" error={form.formState.errors.phone?.message}>
            <PhoneInput id="pf-phone" {...form.register("phone")} />
          </Field>
          <Field label="Email" htmlFor="pf-email" error={errors.email?.message}>
            <Input id="pf-email" type="email" {...form.register("email")} />
          </Field>
        </div>
        <Field
          label={gst ? "Bank or UPI details printed on invoices" : "Payment details printed on invoices"}
          htmlFor="pf-bank"
        >
          <Input id="pf-bank" {...form.register("bank_details")} />
        </Field>
        {gst ? (
          <Field
            label="UPI ID for payments"
            htmlFor="pf-upi"
            hint="Invoices show a QR for the exact balance. Clients scan it with any UPI app and the money goes straight to your bank."
            error={errors.upi_id?.message}
          >
            <Input id="pf-upi" placeholder="e.g. yourstudio@okhdfcbank" {...form.register("upi_id")} />
          </Field>
        ) : null}
        <Field
          label="Payment policy on quotations"
          htmlFor="pf-pay-policy"
          hint="One point per line, e.g. Booking time: 25%. A sent quotation keeps the wording it was sent with."
          error={errors.quote_payment_terms?.message}
        >
          <Textarea id="pf-pay-policy" rows={4} {...form.register("quote_payment_terms")} />
        </Field>
        <Field
          label="Terms and conditions on quotations"
          htmlFor="pf-terms"
          hint="One point per line. Printed at the end of every quotation PDF."
          error={errors.quote_terms?.message}
        >
          <Textarea id="pf-terms" rows={6} {...form.register("quote_terms")} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field
            label={gst ? "GST on automatic invoices" : "Sales tax on automatic invoices"}
            htmlFor="pf-default-tax"
            hint={
              gst
                ? "Used when a booking has no itemised quotation."
                : "Used when a booking has no itemised quotation, and to start new invoices and quotations."
            }
          >
            <NativeSelect id="pf-default-tax" {...form.register("default_tax_mode")}>
              <option value="exclusive">
                {gst ? "Add GST to the booking total" : "Add tax to the booking total"}
              </option>
              <option value="inclusive">
                {gst ? "Booking total includes GST" : "Booking total includes tax"}
              </option>
              <option value="none">{gst ? "No GST" : "No tax"}</option>
            </NativeSelect>
          </Field>
          <Field
            label={gst ? "GST rate" : "Tax rate (%)"}
            htmlFor="pf-default-rate"
            error={errors.default_gst_rate?.message}
          >
            {gst ? (
              <NativeSelect
                id="pf-default-rate"
                disabled={defaultTaxMode === "none"}
                {...form.register("default_gst_rate")}
              >
                {[0, 5, 12, 18, 28].map((r) => (
                  <option key={r} value={r}>
                    {r}%
                  </option>
                ))}
              </NativeSelect>
            ) : (
              <Input
                id="pf-default-rate"
                type="number"
                inputMode="decimal"
                min={0}
                max={30}
                step={0.01}
                className="tabular-nums"
                disabled={defaultTaxMode === "none"}
                {...form.register("default_gst_rate")}
              />
            )}
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-4">
          <Field label="Invoice prefix" htmlFor="pf-inv-prefix" error={errors.invoice_prefix?.message}>
            <Input id="pf-inv-prefix" {...form.register("invoice_prefix")} />
          </Field>
          <Field label="Next no." htmlFor="pf-inv-next">
            <Input id="pf-inv-next" type="number" min={1} {...form.register("next_invoice_number")} />
          </Field>
          <Field label="Receipt prefix" htmlFor="pf-rc-prefix" error={errors.receipt_prefix?.message}>
            <Input id="pf-rc-prefix" {...form.register("receipt_prefix")} />
          </Field>
          <Field label="Next no." htmlFor="pf-rc-next">
            <Input id="pf-rc-next" type="number" min={1} {...form.register("next_receipt_number")} />
          </Field>
          <Field label="Quotation prefix" htmlFor="pf-qt-prefix" error={errors.quote_prefix?.message}>
            <Input id="pf-qt-prefix" {...form.register("quote_prefix")} />
          </Field>
          <Field label="Next no." htmlFor="pf-qt-next">
            <Input id="pf-qt-next" type="number" min={1} {...form.register("next_quote_number")} />
          </Field>
          <Field
            label="Quotes valid for (days)"
            htmlFor="pf-qt-valid"
            className="sm:col-span-2"
            error={errors.quote_valid_days?.message}
          >
            <Input
              id="pf-qt-valid"
              type="number"
              min={1}
              max={365}
              className="tabular-nums"
              {...form.register("quote_valid_days")}
            />
          </Field>
        </div>
        <div className="space-y-2">
          <p className="text-ink text-sm font-medium">Signature</p>
          {profile ? (
            <SignatureUpload profile={profile} />
          ) : (
            <p className="text-ink-muted text-caption">Save the letterhead first, then add a signature.</p>
          )}
        </div>
        <label className="text-ink flex items-center gap-2 text-sm">
          <Checkbox checked={isDefault} onCheckedChange={(v) => form.setValue("is_default", Boolean(v))} />
          Use by default for quotations, invoices and receipts
        </label>
      </form>
      <DialogFooter className="bg-surface sticky bottom-0 z-10">
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            draft.discard();
            onOpenChange(false);
          }}
        >
          Cancel
        </Button>
        <Button
          type="submit"
          form="profile-form"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Saving…" : "Save letterhead"}
        </Button>
      </DialogFooter>
    </>
  );
}

export function ProfileDialog(props: Props & { profile?: S["ProfileOut"] }) {
  return (
    <Dialog open={props.open} onOpenChange={props.onOpenChange}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-xl">
        {props.open ? <ProfileForm {...props} /> : null}
      </DialogContent>
    </Dialog>
  );
}
