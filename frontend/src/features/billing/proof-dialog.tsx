"use client";

import { useState } from "react";
import { toast } from "sonner";

import { ProofPicker } from "@/components/shared/proof-picker";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useRefreshBilling } from "@/features/billing/api";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";

/** Attaches (or replaces) the screenshot or photo of a payment recorded earlier. */
export function PaymentProofDialog({
  payment,
  onOpenChange,
}: {
  payment: { id: string; receipt_number: string; has_proof?: boolean } | null;
  onOpenChange: (open: boolean) => void;
}) {
  return (
    <Dialog open={payment !== null} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        {payment ? <ProofForm payment={payment} onDone={() => onOpenChange(false)} /> : null}
      </DialogContent>
    </Dialog>
  );
}

function ProofForm({
  payment,
  onDone,
}: {
  payment: { id: string; receipt_number: string; has_proof?: boolean };
  onDone: () => void;
}) {
  const refresh = useRefreshBilling();
  const [image, setImage] = useState<string | null>(null);
  const [state, setState] = useState<"idle" | "pending" | "success">("idle");

  async function save() {
    if (!image) return;
    setState("pending");
    try {
      await call(
        api.PUT("/api/v1/billing/payments/{payment_id}/proof", {
          params: { path: { payment_id: payment.id } },
          body: { image },
        }),
      );
      setState("success");
      refresh();
      toast.success(`Proof attached to receipt ${payment.receipt_number}`);
      onDone();
    } catch (e) {
      setState("idle");
      showError(e, "Couldn't attach the proof.");
    }
  }

  return (
    <>
      <DialogHeader>
        <DialogTitle>{payment.has_proof ? "Replace proof" : "Add proof"}</DialogTitle>
        <DialogDescription>
          Keep the UPI screenshot, cheque or bank slip with receipt {payment.receipt_number}.
        </DialogDescription>
      </DialogHeader>
      <ProofPicker value={image} onChange={setImage} hint="Only people with billing access can see it." />
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          Cancel
        </Button>
        <Button type="button" state={state} disabled={!image || state !== "idle"} onClick={() => void save()}>
          Attach proof
        </Button>
      </DialogFooter>
    </>
  );
}
