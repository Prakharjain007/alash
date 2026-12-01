"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Button, buttonVariants } from "@/components/ui/button";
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
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

/** Shown to the family near closing: pay the studio to keep the gallery open longer. */
export function RenewalOffer({ code }: { code: string }) {
  const qc = useQueryClient();
  const key = ["g", code, "renewal"];
  const q = useQuery({
    queryKey: key,
    queryFn: () => call(api.GET("/api/v1/g/{code}/renewal", { params: { path: { code } } })),
    retry: false,
  });
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [reference, setReference] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const o = q.data;
  if (!o || (!o.offered && !o.pending)) return null;

  async function tell() {
    setBusy(true);
    setError(null);
    try {
      const out = await call(
        api.POST("/api/v1/g/{code}/renewal", {
          params: { path: { code } },
          body: { payer_name: name.trim(), reference: reference.trim() || null },
        }),
      );
      qc.setQueryData(key, out);
      setOpen(false);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't send. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      aria-labelledby="renewal"
      className="mb-6 flex flex-col gap-3 rounded-2xl border border-[var(--g-line)] bg-[var(--g-surface)] p-5 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="space-y-1">
        <h2 id="renewal" className="font-display text-xl font-semibold">
          {o.pending ? "Your renewal is with the studio" : "Keep this gallery open longer"}
        </h2>
        <p className="text-sm text-[var(--g-soft)]">
          {o.pending
            ? `${o.studio_name ?? "The studio"} will confirm once they see your payment.`
            : `It closes on ${o.closes_at ? formatDate(o.closes_at) : "soon"}. Keep it ${o.days} more days for ${o.price_paise ? formatPaise(o.price_paise) : ""}.`}
        </p>
      </div>
      {o.pending ? null : (
        <Button className="h-11 shrink-0" onClick={() => setOpen(true)}>
          Keep it open
        </Button>
      )}
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Keep the gallery {o.days} more days</DialogTitle>
            <DialogDescription>
              Pay {o.price_paise ? formatPaise(o.price_paise) : ""} to {o.studio_name}, then tell them here.
              They confirm and the gallery stays open.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            {o.upi_uri ? (
              <a href={o.upi_uri} className={cn(buttonVariants({ variant: "outline" }), "h-11 w-full")}>
                Pay {o.price_paise ? formatPaise(o.price_paise) : ""} with a UPI app
              </a>
            ) : (
              <p className="text-ink-soft text-sm">Pay the studio the way you usually do.</p>
            )}
            <div className="space-y-1.5">
              <Label htmlFor="renew-name">Your name</Label>
              <Input
                id="renew-name"
                className="h-11"
                value={name}
                maxLength={120}
                onChange={(e) => setName(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="renew-ref">UPI transaction ID (UTR) or how you paid</Label>
              <Input
                id="renew-ref"
                className="h-11"
                value={reference}
                maxLength={120}
                onChange={(e) => setReference(e.target.value)}
              />
            </div>
            {error ? (
              <p role="alert" className="text-danger text-sm">
                {error}
              </p>
            ) : null}
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="button" disabled={busy || !name.trim()} onClick={tell}>
              {busy ? "Sending…" : "I've paid"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
