"use client";

import { Copy } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Field } from "@/components/shared/form-layout";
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
import { useBookings, type S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";

import { useDuplicateQuotation } from "./api";

/**
 * Copies this quotation into another booking as a new draft. The packages, prices, design and notes
 * come along; the dates, functions and names are the other booking's. Nothing sent or accepted is copied.
 */
export function DuplicateQuoteDialog({
  q,
  currentOrderId,
  open,
  onOpenChange,
}: {
  q: S["QuotationOut"];
  currentOrderId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const router = useRouter();
  const [search, setSearch] = useState("");
  const [target, setTarget] = useState("");
  const bookings = useBookings({ q: search, offset: 0 });
  const duplicate = useDuplicateQuotation(q.id);
  const choices = (bookings.data?.items ?? []).filter(
    (b) => b.id !== currentOrderId && b.status !== "cancelled",
  );
  const label = (b: S["OrderSummary"]) =>
    `${b.title} · ${b.client_name}${b.first_date ? ` · ${formatDate(b.first_date)}` : ""} (${b.number})`;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Copy to another booking</DialogTitle>
          <DialogDescription>
            The packages, prices, add-ons, design and notes of{" "}
            <span className="text-ink font-semibold">{q.title}</span> become a new draft there, with that
            booking&apos;s dates, functions and names. Nothing sent or accepted is copied.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <Field label="Find a booking" htmlFor="dup-search">
            <Input
              id="dup-search"
              placeholder="Couple, client or booking number"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setTarget("");
              }}
            />
          </Field>
          <Field
            label="Copy into"
            htmlFor="dup-target"
            hint={
              bookings.isPending
                ? "Loading bookings…"
                : choices.length
                  ? undefined
                  : "No other bookings match."
            }
          >
            <NativeSelect
              id="dup-target"
              value={target}
              disabled={!choices.length}
              onChange={(e) => setTarget(e.target.value)}
            >
              <option value="">Choose a booking…</option>
              {choices.map((b) => (
                <option key={b.id} value={b.id}>
                  {label(b)}
                </option>
              ))}
            </NativeSelect>
          </Field>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button
            disabled={!target || duplicate.isPending}
            onClick={() =>
              duplicate.mutate(target, {
                onSuccess: () => {
                  toast.success("Copied as a new draft. Opening that booking.");
                  onOpenChange(false);
                  router.push(`/bookings/${target}?tab=quotation`);
                },
                onError: (e) =>
                  toast.error(e instanceof ApiError ? e.message : "Couldn't copy the quotation."),
              })
            }
          >
            <Copy className="size-4" aria-hidden />
            {duplicate.isPending ? "Copying…" : "Copy as a draft"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
