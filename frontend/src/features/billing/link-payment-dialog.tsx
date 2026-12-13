"use client";

import { useState } from "react";
import { toast } from "sonner";

import { Field } from "@/components/shared/form-layout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { NativeSelect } from "@/components/ui/native-select";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { formatDate, formatPaise } from "@/lib/format";

import { useInvoices, useLinkPayment } from "./api";

/**
 * Counts a payment recorded earlier towards one of the client's open invoices. Only invoices with
 * enough balance left are offered; the server checks the same rules.
 */
function LinkBody({
  payment,
  onOpenChange,
}: {
  payment: S["PaymentOut"];
  onOpenChange: (o: boolean) => void;
}) {
  const invoices = useInvoices({ client_id: payment.client_id, limit: 100 });
  const link = useLinkPayment();
  const [chosen, setChosen] = useState("");
  const [error, setError] = useState<string | null>(null);
  const open = (invoices.data?.items ?? []).filter(
    (i) =>
      i.status === "issued" &&
      i.total_paise - i.credited_paise - i.paid_paise >= payment.amount_paise &&
      (!payment.order_id || !i.order_id || i.order_id === payment.order_id),
  );

  async function save() {
    setError(null);
    try {
      const p = await link.mutateAsync({ paymentId: payment.id, invoiceId: chosen });
      toast.success(`Receipt ${p.receipt_number} now counts towards ${p.invoice_number}`);
      onOpenChange(false);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't link the payment.");
    }
  }

  return (
    <>
      <DialogHeader>
        <DialogTitle>Count towards an invoice</DialogTitle>
        <DialogDescription>
          Receipt {payment.receipt_number}: {formatPaise(payment.amount_paise)} from {payment.client_name} on{" "}
          {formatDate(payment.paid_on)}.
        </DialogDescription>
      </DialogHeader>
      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      <Field
        label="Invoice"
        htmlFor="link-invoice"
        hint={
          invoices.data && open.length === 0
            ? "No open invoice for this client has enough balance left for this payment."
            : "Only invoices with at least this much still due are listed."
        }
      >
        <NativeSelect
          id="link-invoice"
          value={chosen}
          onChange={(e) => setChosen(e.target.value)}
          disabled={open.length === 0}
        >
          <option value="">Choose an invoice</option>
          {open.map((i) => (
            <option key={i.id} value={i.id}>
              {i.number}: {formatPaise(i.total_paise - i.credited_paise - i.paid_paise)} due
            </option>
          ))}
        </NativeSelect>
      </Field>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
          Cancel
        </Button>
        <Button type="button" disabled={!chosen || link.isPending} onClick={save}>
          {link.isPending ? "Saving…" : "Count towards invoice"}
        </Button>
      </DialogFooter>
    </>
  );
}

export function LinkPaymentDialog({
  payment,
  onOpenChange,
}: {
  payment: S["PaymentOut"] | null;
  onOpenChange: (open: boolean) => void;
}) {
  return (
    <Dialog open={payment !== null} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        {payment ? <LinkBody payment={payment} onOpenChange={onOpenChange} /> : null}
      </DialogContent>
    </Dialog>
  );
}
