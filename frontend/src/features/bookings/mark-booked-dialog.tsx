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
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { useCan } from "@/features/auth/me-context";
import { METHOD_LABELS, useRefreshBilling } from "@/features/billing/api";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatPaise, rupeesToPaise } from "@/lib/format";
import { useRegion } from "@/lib/region";

import { ClashList } from "./parts";

/**
 * The family said yes. Dates and crew are checked again (someone may have booked them while the
 * family decided), the advance can be recorded, and the quotation they agreed to is fixed.
 */
export function MarkBookedDialog({
  booking,
  open,
  onOpenChange,
  onBooked,
}: {
  booking: S["OrderOut"];
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onBooked: (booking: S["OrderOut"]) => void;
}) {
  const { symbol } = useRegion();
  const can = useCan();
  const takesMoney = can("billing.manage");
  const refreshBilling = useRefreshBilling();
  const [advance, setAdvance] = useState("");
  const [method, setMethod] = useState<S["PaymentMethod"]>("cash");
  const [clashes, setClashes] = useState<S["Clash"][]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(acknowledge: boolean) {
    setError(null);
    const advancePaise = advance.trim() ? rupeesToPaise(advance) : 0;
    if (advancePaise === null) return setError("Enter the advance in rupees, e.g. 50000.");
    if (booking.total_amount_paise && advancePaise > booking.total_amount_paise)
      return setError(
        `The advance can't be more than the total (${formatPaise(booking.total_amount_paise)}).`,
      );
    setBusy(true);
    try {
      const booked = await call(
        api.POST("/api/v1/bookings/{order_id}/confirm", {
          params: { path: { order_id: booking.id } },
          body: { acknowledge_clashes: acknowledge, advance_paise: advancePaise, advance_method: method },
        }),
      );
      toast.success(
        advancePaise
          ? `Booked. Advance of ${formatPaise(advancePaise)} recorded.`
          : "Booked. Dates are now held.",
      );
      onBooked(booked);
      refreshBilling(); // the advance and the agreed quotation version
      onOpenChange(false);
    } catch (e) {
      if (e instanceof ApiError && e.code === "booking_clash") {
        setClashes(e.clashes());
      } else {
        setError(e instanceof ApiError ? e.message : "Couldn't mark it booked.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) {
          setClashes([]);
          setError(null);
        }
        onOpenChange(o);
      }}
    >
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Mark {booking.title} as booked</DialogTitle>
          <DialogDescription>
            Its {booking.functions.length} {booking.functions.length === 1 ? "function" : "functions"} stop
            being tentative and hold their dates and crew. The quotation version you last sent becomes the
            agreed one.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          {clashes.length > 0 ? (
            <div className="space-y-2">
              <ClashList clashes={clashes} />
              <p className="text-ink-soft text-sm">
                Booked work was added on these dates while the family decided. You can still book it.
              </p>
            </div>
          ) : null}
          {takesMoney ? (
            <div className="grid gap-4 sm:grid-cols-2">
              <Field
                label={`Advance received (${symbol})`}
                htmlFor="mb-advance"
                hint="Optional. Recorded as a payment."
              >
                <Input
                  id="mb-advance"
                  inputMode="decimal"
                  placeholder="e.g. 50000"
                  value={advance}
                  onChange={(e) => setAdvance(e.target.value)}
                />
              </Field>
              <Field label="Paid by" htmlFor="mb-method">
                <NativeSelect
                  id="mb-method"
                  value={method}
                  disabled={!advance.trim()}
                  onChange={(e) => setMethod(e.target.value as S["PaymentMethod"])}
                >
                  {Object.entries(METHOD_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </NativeSelect>
              </Field>
            </div>
          ) : null}
        </div>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
            Not yet
          </Button>
          <Button type="button" disabled={busy} onClick={() => void submit(clashes.length > 0)}>
            {busy ? "Booking…" : clashes.length > 0 ? "Book anyway" : "Mark as booked"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
