"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { useMembers } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

/** Owners and managers: who may open this booking's photos and gallery to edit (and nothing else). */
export function EditorsPanel({ orderId }: { orderId: string }) {
  const qc = useQueryClient();
  const members = useMembers();
  const editors = useQuery({
    queryKey: ["booking", orderId, "editors"],
    queryFn: () =>
      call(api.GET("/api/v1/bookings/{order_id}/editors", { params: { path: { order_id: orderId } } })),
  });
  const [picked, setPicked] = useState<string[] | null>(null);
  const [busy, setBusy] = useState(false);
  const current = editors.data?.membership_ids ?? [];
  const chosen = picked ?? current;
  // Owners and managers already see every booking; offer the rest of the team.
  const team = (members.data ?? []).filter((m) => m.role !== "owner" && m.role !== "manager");
  const dirty = JSON.stringify([...chosen].sort()) !== JSON.stringify([...current].sort());

  async function save() {
    setBusy(true);
    try {
      const saved = await call(
        api.PUT("/api/v1/bookings/{order_id}/editors", {
          params: { path: { order_id: orderId } },
          body: { membership_ids: chosen },
        }),
      );
      qc.setQueryData(["booking", orderId, "editors"], saved);
      setPicked(null);
      toast.success("Editing access saved");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't save who can edit.");
    } finally {
      setBusy(false);
    }
  }

  if (editors.isError || members.isError) return null;
  return (
    <Panel className="space-y-3">
      <div>
        <h3 className="text-subsection text-ink font-semibold">Editing access</h3>
        <p className="text-ink-soft text-sm">
          Team members ticked here can open this booking&apos;s photos and gallery, without seeing your other
          bookings or money.
        </p>
      </div>
      {team.length === 0 ? (
        <p className="text-ink-muted text-sm">Invite an editor from Team to give them access here.</p>
      ) : (
        <ul className="space-y-2">
          {team.map((m) => {
            const id = `editor-${m.id}`;
            return (
              <li key={m.id} className="flex items-center gap-3">
                <Checkbox
                  id={id}
                  checked={chosen.includes(m.id)}
                  onCheckedChange={(v) => setPicked(v ? [...chosen, m.id] : chosen.filter((x) => x !== m.id))}
                />
                <label htmlFor={id} className="text-ink text-sm">
                  {m.full_name ?? m.email} <span className="text-ink-muted">({m.role})</span>
                </label>
              </li>
            );
          })}
        </ul>
      )}
      {team.length ? (
        <div className="flex justify-end">
          <Button type="button" variant="outline" disabled={busy || !dirty} onClick={save}>
            {busy ? "Saving…" : "Save editing access"}
          </Button>
        </div>
      ) : null}
    </Panel>
  );
}
