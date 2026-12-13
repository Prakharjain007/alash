"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { DatePicker } from "@/components/shared/date-picker";
import { Field } from "@/components/shared/form-layout";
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
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Panel } from "@/components/layout/page";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatPaise, paiseToRupeesInput, rupeesToPaise, toIsoDate } from "@/lib/format";
import { useRegion } from "@/lib/region";

import { billingKeys, METHOD_LABELS, useRefreshBilling } from "./api";
import { TABLE_FIGURE } from "./parts";

const METHODS = Object.keys(METHOD_LABELS) as S["PaymentMethod"][];
const money = (v: string) => v.trim() === "" || (rupeesToPaise(v) ?? 0) > 0;

const schema = z.object({
  full: z.boolean(),
  amount: z.string().refine(money, "Enter an amount in rupees"),
  issue_date: z.string().min(1, "Pick a date"),
  reason: z.string().trim().min(3, "Say why, e.g. a function was dropped").max(300),
  refund: z.boolean(),
  refund_amount: z.string().refine(money, "Enter an amount in rupees"),
  refund_method: z.enum(["cash", "upi", "bank_transfer", "card", "cheque", "other"]),
  refund_on: z.string(),
  refund_reference: z.string().max(120),
});

/** The invoice's credit notes (GST credit notes lowering what it charges). */
export function useCreditNotes(invoiceId: string) {
  return useQuery({
    queryKey: [...billingKeys.all, "credit-notes", invoiceId],
    queryFn: () =>
      call(
        api.GET("/api/v1/billing/invoices/{invoice_id}/credit-notes", {
          params: { path: { invoice_id: invoiceId } },
        }),
      ),
  });
}

function CreditNoteForm({ invoice, onClose }: { invoice: S["InvoiceOut"]; onClose: () => void }) {
  const { symbol } = useRegion();
  const refresh = useRefreshBilling();
  const [error, setError] = useState<string | null>(null);
  const left = invoice.total_paise - invoice.credited_paise;
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: {
      full: false,
      amount: "",
      issue_date: toIsoDate(new Date()),
      reason: "",
      refund: false,
      refund_amount: "",
      refund_method: "upi",
      refund_on: toIsoDate(new Date()),
      refund_reference: "",
    },
  });
  const full = useWatch({ control: form.control, name: "full" });
  const refund = useWatch({ control: form.control, name: "refund" });
  const errors = form.formState.errors;

  const onSubmit = form.handleSubmit(async (v) => {
    setError(null);
    const amount = full ? null : rupeesToPaise(v.amount);
    if (!full && !amount) return form.setError("amount", { message: "Enter the amount to credit" });
    const refundPaise = v.refund ? rupeesToPaise(v.refund_amount) : null;
    if (v.refund && !refundPaise)
      return form.setError("refund_amount", { message: "Enter the amount paid back" });
    try {
      const cn = await call(
        api.POST("/api/v1/billing/invoices/{invoice_id}/credit-notes", {
          params: { path: { invoice_id: invoice.id } },
          body: {
            full,
            amount_paise: amount,
            issue_date: v.issue_date,
            reason: v.reason.trim(),
            refund: refundPaise
              ? {
                  amount_paise: refundPaise,
                  method: v.refund_method,
                  paid_on: v.refund_on || v.issue_date,
                  reference: v.refund_reference.trim() || null,
                }
              : null,
          },
        }),
      );
      refresh();
      toast.success(`Credit note ${cn.number} issued`);
      onClose();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't issue the credit note.");
    }
  });

  return (
    <>
      <DialogHeader>
        <DialogTitle>Issue credit note</DialogTitle>
        <DialogDescription>
          Lowers what invoice {invoice.number} charges, with its GST, without changing the invoice. Up to{" "}
          {formatPaise(left)} can still be credited.
        </DialogDescription>
      </DialogHeader>
      <form id="credit-note-form" noValidate className="space-y-4" onSubmit={onSubmit}>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <label className="flex items-center gap-2 text-sm">
          <Checkbox
            checked={full}
            onCheckedChange={(c) => {
              form.setValue("full", Boolean(c));
              if (c) form.setValue("amount", paiseToRupeesInput(left));
            }}
          />
          Credit everything still on this invoice
        </label>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field
            label={`Amount, tax included (${symbol})`}
            required
            htmlFor="cn-amount"
            error={errors.amount?.message}
          >
            <Input id="cn-amount" inputMode="decimal" disabled={full} {...form.register("amount")} />
          </Field>
          <Field label="Date" required htmlFor="cn-date" error={errors.issue_date?.message}>
            <Controller
              control={form.control}
              name="issue_date"
              render={({ field, fieldState }) => (
                <DatePicker
                  id="cn-date"
                  value={field.value}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                  invalid={!!fieldState.error}
                />
              )}
            />
          </Field>
        </div>
        <Field
          label="Reason"
          required
          htmlFor="cn-reason"
          error={errors.reason?.message}
          hint="Printed on the credit note."
        >
          <Input id="cn-reason" {...form.register("reason")} />
        </Field>
        {invoice.paid_paise > 0 ? (
          <>
            <label className="flex items-center gap-2 text-sm">
              <Checkbox checked={refund} onCheckedChange={(c) => form.setValue("refund", Boolean(c))} />
              I&apos;m paying money back to the client now
            </label>
            {refund ? (
              <div className="border-line space-y-4 border-t pt-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field
                    label={`Refund (${symbol})`}
                    required
                    htmlFor="cn-refund"
                    error={errors.refund_amount?.message}
                    hint={`Received so far: ${formatPaise(invoice.paid_paise)}`}
                  >
                    <Input id="cn-refund" inputMode="decimal" {...form.register("refund_amount")} />
                  </Field>
                  <Field label="Paid back on" htmlFor="cn-refund-date">
                    <Controller
                      control={form.control}
                      name="refund_on"
                      render={({ field }) => (
                        <DatePicker id="cn-refund-date" value={field.value} onChange={field.onChange} />
                      )}
                    />
                  </Field>
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label="Method" htmlFor="cn-refund-method">
                    <NativeSelect id="cn-refund-method" {...form.register("refund_method")}>
                      {METHODS.map((m) => (
                        <option key={m} value={m}>
                          {METHOD_LABELS[m]}
                        </option>
                      ))}
                    </NativeSelect>
                  </Field>
                  <Field label="Reference (UTR, cheque no.)" htmlFor="cn-refund-ref">
                    <Input id="cn-refund-ref" {...form.register("refund_reference")} />
                  </Field>
                </div>
              </div>
            ) : null}
          </>
        ) : null}
      </form>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" form="credit-note-form" disabled={form.formState.isSubmitting}>
          {form.formState.isSubmitting ? "Issuing…" : "Issue credit note"}
        </Button>
      </DialogFooter>
    </>
  );
}

export function CreditNoteDialog({
  invoice,
  open,
  onOpenChange,
}: {
  invoice: S["InvoiceOut"];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        {open ? <CreditNoteForm invoice={invoice} onClose={() => onOpenChange(false)} /> : null}
      </DialogContent>
    </Dialog>
  );
}

/** The invoice's credit notes with their PDFs. Renders nothing when there are none. */
export function CreditNotesTable({ notes }: { notes: S["CreditNoteOut"][] }) {
  return (
    <Panel flush>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Credit note</TableHead>
            <TableHead>Date</TableHead>
            <TableHead className="hidden sm:table-cell">Reason</TableHead>
            <TableHead className="text-right">Amount</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {notes.map((n) => (
            <TableRow key={n.id}>
              <TableCell>
                <a
                  href={`/api/v1/billing/credit-notes/${n.id}/pdf`}
                  className="text-ink font-medium hover:underline"
                >
                  {n.number}
                </a>
                {n.refund_paise ? (
                  <span className="text-ink-soft text-caption block">
                    {formatPaise(n.refund_paise)} refunded
                  </span>
                ) : null}
              </TableCell>
              <TableCell className="text-ink-soft">{formatDate(n.issue_date)}</TableCell>
              <TableCell className="text-ink-soft hidden sm:table-cell">{n.reason}</TableCell>
              <TableCell className={TABLE_FIGURE}>{formatPaise(n.total_paise)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Panel>
  );
}
