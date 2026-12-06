"use client";

import { useState } from "react";
import { toast } from "sonner";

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
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useRefreshBookings, type S } from "@/features/studio-data";
import { useRegion } from "@/lib/region";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

export type CrewTermsTarget = { booking: S["OrderOut"]; fn: S["FunctionOut"]; crew: S["CrewRef"] };

/**
 * What one crew member is paid for one function and what they should do there. The fee starts from
 * their daily rate; the brief goes into their WhatsApp message.
 */
export function CrewTermsDialog({
  target,
  canSeeFees,
  onClose,
}: {
  target: CrewTermsTarget | null;
  canSeeFees: boolean;
  onClose: () => void;
}) {
  return (
    <Dialog open={target !== null} onOpenChange={(o) => (o ? null : onClose())}>
      <DialogContent className="sm:max-w-md">
        {target ? (
          <Form
            key={`${target.fn.id}-${target.crew.id}`}
            target={target}
            canSeeFees={canSeeFees}
            onClose={onClose}
          />
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

function Form({
  target,
  canSeeFees,
  onClose,
}: {
  target: CrewTermsTarget;
  canSeeFees: boolean;
  onClose: () => void;
}) {
  const { booking, fn, crew } = target;
  const { symbol } = useRegion();
  const refresh = useRefreshBookings();
  const [fee, setFee] = useState(crew.fee_paise != null ? String(crew.fee_paise / 100) : "");
  const [brief, setBrief] = useState(crew.brief ?? "");
  const [busy, setBusy] = useState(false);

  async function save() {
    setBusy(true);
    try {
      const body: S["CrewAssignmentUpdate"] = { brief: brief.trim() || null };
      if (canSeeFees) body.fee_paise = fee.trim() ? Math.round(Number(fee) * 100) : null;
      refresh(
        await call(
          api.PATCH("/api/v1/bookings/{order_id}/functions/{function_id}/crew/{crew_id}", {
            params: { path: { order_id: booking.id, function_id: fn.id, crew_id: crew.id } },
            body,
          }),
        ),
      );
      toast.success(`Saved for ${crew.name}`);
      onClose();
    } catch (e) {
      toast.error(
        e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : "Couldn't save.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <DialogHeader>
        <DialogTitle>
          {crew.name} at {fn.name}
        </DialogTitle>
        <DialogDescription>Their brief is added to the WhatsApp message you send them.</DialogDescription>
      </DialogHeader>
      {canSeeFees ? (
        <div className="space-y-1.5">
          <Label htmlFor="crew-fee">Fee for this function ({symbol})</Label>
          <Input
            id="crew-fee"
            inputMode="decimal"
            placeholder="No fee"
            value={fee}
            onChange={(e) => setFee(e.target.value.replace(/[^\d.]/g, ""))}
          />
        </div>
      ) : null}
      <div className="space-y-1.5">
        <Label htmlFor="crew-brief">Brief</Label>
        <Textarea
          id="crew-brief"
          rows={3}
          maxLength={300}
          placeholder="e.g. Candids of the bride's side; reach by 4 pm"
          value={brief}
          onChange={(e) => setBrief(e.target.value)}
        />
      </div>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" disabled={busy}>
          Save
        </Button>
      </DialogFooter>
    </form>
  );
}
