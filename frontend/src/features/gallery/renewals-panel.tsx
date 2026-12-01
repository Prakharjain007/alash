"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatDateTime, formatPaise } from "@/lib/format";

const STATUS: Record<
  S["RenewalOut"]["status"],
  { label: string; variant: "warning" | "success" | "neutral" }
> = {
  requested: { label: "Check payment", variant: "warning" },
  confirmed: { label: "Renewed", variant: "success" },
  declined: { label: "Declined", variant: "neutral" },
};

/** Paid renewals the family asked for: confirm once the money arrives (or decline). Hidden when none. */
export function RenewalsPanel({ orderId }: { orderId: string }) {
  const qc = useQueryClient();
  const key = ["gallery", orderId, "renewals"];
  const q = useQuery({
    queryKey: key,
    queryFn: () =>
      call(
        api.GET("/api/v1/galleries/orders/{order_id}/renewals", { params: { path: { order_id: orderId } } }),
      ),
  });
  const [busy, setBusy] = useState<string | null>(null);
  if (!q.data?.length) return null;

  async function decide(r: S["RenewalOut"], confirm: boolean) {
    setBusy(r.id);
    try {
      const path = { params: { path: { renewal_id: r.id } } };
      const list = await call(
        confirm
          ? api.POST("/api/v1/galleries/renewals/{renewal_id}/confirm", path)
          : api.POST("/api/v1/galleries/renewals/{renewal_id}/decline", path),
      );
      qc.setQueryData(key, list);
      await qc.invalidateQueries({ queryKey: ["gallery", orderId] });
      toast.success(confirm ? "Renewed. The gallery stays open longer." : "Renewal declined");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't update the renewal.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <Panel className="space-y-3">
      <div>
        <h3 className="text-subsection text-ink font-semibold">Paid renewals</h3>
        <p className="text-ink-soft text-sm">
          The family paid you to keep the gallery open. Check the money arrived, then confirm.
        </p>
      </div>
      <ul className="divide-line divide-y">
        {q.data.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5">
            <div className="min-w-0">
              <p className="text-ink text-sm font-medium">
                {r.payer_name} · {formatPaise(r.amount_paise)} for {r.days} days
              </p>
              <p className="text-ink-muted text-caption">
                {r.reference ? `Ref ${r.reference} · ` : ""}
                {formatDateTime(r.created_at)}
                {r.new_expires_at ? ` · now open until ${formatDate(r.new_expires_at)}` : ""}
              </p>
            </div>
            {r.status === "requested" ? (
              <div className="flex gap-2">
                <Button size="sm" variant="ghost" disabled={busy === r.id} onClick={() => decide(r, false)}>
                  Decline
                </Button>
                <Button size="sm" variant="outline" disabled={busy === r.id} onClick={() => decide(r, true)}>
                  Payment received
                </Button>
              </div>
            ) : (
              <Badge variant={STATUS[r.status].variant}>{STATUS[r.status].label}</Badge>
            )}
          </li>
        ))}
      </ul>
    </Panel>
  );
}
