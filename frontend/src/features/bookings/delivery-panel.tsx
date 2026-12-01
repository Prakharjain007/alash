"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Printer } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { DatePicker } from "@/components/shared/date-picker";
import { Field } from "@/components/shared/form-layout";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { keys, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";

const SIZES = [
  { value: "4x6", label: "4 × 6 in (courier)" },
  { value: "4x4", label: "4 × 4 in" },
  { value: "a6", label: "A6" },
  { value: "a5", label: "A5" },
  { value: "a4", label: "A4" },
  { value: "custom", label: "Custom size" },
] as const;
type Size = (typeof SIZES)[number]["value"];

/** Sending the album, prints or drive: dispatch dates and a printable courier label. */
export function DeliveryPanel({ booking, writable }: { booking: S["OrderOut"]; writable: boolean }) {
  const qc = useQueryClient();
  const [dispatchOn, setDispatchOn] = useState(booking.dispatch_on ?? "");
  const [deliverBy, setDeliverBy] = useState(booking.deliver_by ?? "");
  const [note, setNote] = useState(booking.dispatch_note ?? "");
  const [size, setSize] = useState<Size>("4x6");
  const [w, setW] = useState("100");
  const [h, setH] = useState("150");
  const [busy, setBusy] = useState(false);
  const dirty =
    dispatchOn !== (booking.dispatch_on ?? "") ||
    deliverBy !== (booking.deliver_by ?? "") ||
    note !== (booking.dispatch_note ?? "");
  const lateOrder = Boolean(dispatchOn && deliverBy && deliverBy < dispatchOn);

  async function save() {
    setBusy(true);
    try {
      const updated = await call(
        api.PATCH("/api/v1/bookings/{order_id}", {
          params: { path: { order_id: booking.id } },
          body: {
            dispatch_on: dispatchOn || null,
            deliver_by: deliverBy || null,
            dispatch_note: note.trim() || null,
          },
        }),
      );
      qc.setQueryData(keys.booking(booking.id), updated);
      toast.success("Delivery dates saved");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't save the dates.");
    } finally {
      setBusy(false);
    }
  }

  const query = new URLSearchParams({ size });
  if (size === "custom") {
    query.set("width_mm", w);
    query.set("height_mm", h);
  }
  const customOk =
    size !== "custom" || (Number(w) >= 50 && Number(w) <= 300 && Number(h) >= 50 && Number(h) <= 420);

  return (
    <Panel className="space-y-4">
      <div>
        <h3 className="text-subsection text-ink font-semibold">Delivery</h3>
        <p className="text-ink-soft text-sm">
          {booking.dispatch_on
            ? `Leaves ${formatDate(booking.dispatch_on)}${booking.deliver_by ? `, due ${formatDate(booking.deliver_by)}` : ""}.`
            : "When the album, prints or drive leave, and a label for the courier."}
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Dispatch on" htmlFor="dl-on">
          <DatePicker id="dl-on" value={dispatchOn} onChange={setDispatchOn} disabled={!writable} />
        </Field>
        <Field
          label="Should arrive by"
          htmlFor="dl-by"
          error={lateOrder ? "This is before the dispatch date" : undefined}
        >
          <DatePicker
            id="dl-by"
            value={deliverBy}
            onChange={setDeliverBy}
            disabled={!writable}
            invalid={lateOrder}
          />
        </Field>
      </div>
      <Field label="What's in it" htmlFor="dl-note" hint="Printed on the label, e.g. Album + 2 frames">
        <Input
          id="dl-note"
          value={note}
          maxLength={200}
          disabled={!writable}
          onChange={(e) => setNote(e.target.value)}
        />
      </Field>
      {writable ? (
        <div className="flex justify-end">
          <Button type="button" variant="outline" disabled={busy || !dirty || lateOrder} onClick={save}>
            {busy ? "Saving…" : "Save delivery dates"}
          </Button>
        </div>
      ) : null}
      <div className="border-line flex flex-wrap items-end gap-3 border-t pt-4">
        <Field label="Label size" htmlFor="dl-size" className="w-48">
          <NativeSelect id="dl-size" value={size} onChange={(e) => setSize(e.target.value as Size)}>
            {SIZES.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </NativeSelect>
        </Field>
        {size === "custom" ? (
          <>
            <Field label="Width (mm)" htmlFor="dl-w" className="w-28">
              <Input id="dl-w" inputMode="numeric" value={w} onChange={(e) => setW(e.target.value)} />
            </Field>
            <Field label="Height (mm)" htmlFor="dl-h" className="w-28">
              <Input id="dl-h" inputMode="numeric" value={h} onChange={(e) => setH(e.target.value)} />
            </Field>
          </>
        ) : null}
        <a
          href={customOk ? `/api/v1/bookings/${booking.id}/label.pdf?${query.toString()}` : undefined}
          target="_blank"
          rel="noopener"
          aria-disabled={!customOk}
          className={buttonVariants({ variant: "outline" })}
        >
          <Printer data-icon="inline-start" aria-hidden /> Print label
        </a>
      </div>
      <p className="text-ink-muted text-caption">
        The label uses the client&apos;s saved address and your studio address as the return address.
      </p>
    </Panel>
  );
}
