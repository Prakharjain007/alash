"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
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
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

const LABEL: Record<
  S["ClientOut"]["status"],
  { text: string; tone: "info" | "success" | "neutral" | "danger" }
> = {
  lead: { text: "Lead", tone: "info" },
  booked: { text: "Booked", tone: "success" },
  past: { text: "Past client", tone: "neutral" },
  lost: { text: "Lost", tone: "danger" },
};

/** Where the client stands: worked out from their bookings, except "Lost", which the studio sets. */
export function ClientStatusBadge({ client }: { client: S["ClientOut"] }) {
  const s = LABEL[client.status];
  return (
    <Badge
      variant={s.tone}
      title={client.status === "lost" && client.lost_reason ? client.lost_reason : undefined}
    >
      {s.text}
    </Badge>
  );
}

/** "Mark as lost" (with an optional reason) or "Not lost anymore", for studios that can edit clients. */
export function LostAction({ client }: { client: S["ClientOut"] }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const path = { params: { path: { client_id: client.id } } };

  async function run(action: Promise<S["ClientOut"]>, done: string) {
    try {
      qc.setQueryData(["client", client.id], await action);
      void qc.invalidateQueries({ queryKey: ["clients"] });
      toast.success(done);
      setOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't save.");
    }
  }

  if (client.status === "lost")
    return (
      <Button
        variant="outline"
        onClick={() =>
          run(call(api.DELETE("/api/v1/clients/{client_id}/lost", path)), "Status is back to normal")
        }
      >
        Not lost anymore
      </Button>
    );
  return (
    <>
      <Button variant="ghost" onClick={() => setOpen(true)}>
        Mark as lost
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-md">
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              void run(
                call(
                  api.PUT("/api/v1/clients/{client_id}/lost", {
                    ...path,
                    body: { reason: reason.trim() || null },
                  }),
                ),
                `${client.full_name} marked as lost`,
              );
            }}
          >
            <DialogHeader>
              <DialogTitle>Mark {client.full_name} as lost</DialogTitle>
              <DialogDescription>
                For a family that went with another studio. You can undo this anytime.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-1.5">
              <Label htmlFor="lost-reason">Reason (optional)</Label>
              <Input
                id="lost-reason"
                maxLength={200}
                placeholder="e.g. Budget, dates didn't work"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setOpen(false)}>
                Cancel
              </Button>
              <Button type="submit">Mark as lost</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}
