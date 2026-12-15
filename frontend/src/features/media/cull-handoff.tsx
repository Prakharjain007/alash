"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Aperture, Loader2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { CopyMorphIcon, useCopy } from "@/components/shared/copy-button";
import { NextStep } from "@/components/shared/next-step";
import { TONE_TILE } from "@/components/shared/tone";
import { Button } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import { galleryKeys } from "@/features/gallery/api";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { cn } from "@/lib/utils";

import { mediaKeys } from "./api";

const handoffKey = (orderId: string) => ["media", "cull-handoff", orderId] as const;

/** What Slate Cull sent to this booking; polls while uploaded photos are still being processed. */
export function useCullHandoff(orderId: string) {
  const can = useCan();
  return useQuery({
    queryKey: handoffKey(orderId),
    queryFn: () =>
      call(api.GET("/api/v1/cull/studio/{order_id}/handoff", { params: { path: { order_id: orderId } } })),
    enabled: can("media.manage"),
    refetchInterval: (q) => (q.state.data && q.state.data.processing > 0 ? 4000 : false),
  });
}

/** True while culled photos wait to be added: that is the Album selection tab's next step. */
export function cullPending(data: { waiting: number; processing: number } | undefined) {
  return Boolean(data && (data.waiting > 0 || data.processing > 0));
}

const photos = (n: number) => `${n} ${n === 1 ? "photo" : "photos"}`;

function ConnectionCodeButton() {
  const can = useCan();
  const [busy, setBusy] = useState(false);
  const { copied, copy } = useCopy();
  if (!can("bookings.read_all")) return null;
  return (
    <Button
      variant="outline"
      disabled={busy}
      onClick={async () => {
        setBusy(true);
        try {
          const connection = await call(api.POST("/api/v1/cull/connection"));
          if (await copy(connection.token)) toast.success("Connection code copied. Paste it in Slate Cull.");
        } catch (e) {
          showError(e, "Couldn’t copy the Slate Cull connection code.");
        } finally {
          setBusy(false);
        }
      }}
    >
      <CopyMorphIcon copied={copied} />
      Copy Slate Cull connection code
    </Button>
  );
}

/**
 * Slate Cull on the Album selection tab. Culled photos arrive privately; while some wait, this is the
 * tab's next step ("Add to album selection"), which leads straight into sharing and sending the
 * couple's link. Otherwise it is a quiet card with the connection code for the desktop app.
 */
export function CullHandoff({ orderId }: { orderId: string }) {
  const qc = useQueryClient();
  const handoff = useCullHandoff(orderId);
  const publish = useMutation({
    mutationFn: () =>
      call(
        api.POST("/api/v1/cull/studio/{order_id}/handoff/publish", {
          params: { path: { order_id: orderId } },
        }),
      ),
    onSuccess: (data) => {
      qc.setQueryData(handoffKey(orderId), data);
      void qc.invalidateQueries({ queryKey: galleryKeys.gallery(orderId) });
      void qc.invalidateQueries({ queryKey: mediaKeys.folders(orderId) });
      toast.success("Culled photos added to album selection");
    },
    onError: (e) => showError(e, "Couldn’t add the culled photos."),
  });
  if (!handoff.data) return null;
  const { waiting, processing, added, folders } = handoff.data;

  if (cullPending(handoff.data)) {
    const fresh = folders.filter((f) => f.hidden);
    const failed = fresh.some((f) => f.failed > 0);
    return (
      <NextStep
        icon={Aperture}
        tone="peacock"
        label="From Slate Cull"
        title={
          waiting
            ? `${photos(waiting)} culled and ready for album selection`
            : `${photos(processing)} from Slate Cull are still processing`
        }
        body={[
          fresh.map((f) => f.name).join(", ") + ".",
          waiting && processing ? `${photos(processing)} more still processing.` : null,
          "The couple sees them once you add them.",
          failed ? "Some photos failed; send them again from Slate Cull." : null,
        ]
          .filter(Boolean)
          .join(" ")}
        action={
          <Button disabled={!waiting || publish.isPending} onClick={() => publish.mutate()}>
            {publish.isPending || !waiting ? <Loader2 className="size-4 animate-spin" aria-hidden /> : null}
            {waiting ? "Add to album selection" : "Processing…"}
          </Button>
        }
      />
    );
  }

  return (
    <div className="border-line bg-surface shadow-card flex flex-wrap items-center gap-4 rounded-2xl border p-4 sm:p-5">
      <span
        aria-hidden
        className={cn("flex size-10 shrink-0 items-center justify-center rounded-xl", TONE_TILE.peacock)}
      >
        <Aperture className="size-5" />
      </span>
      <div className="min-w-60 flex-1">
        <p className="text-ink text-subsection font-semibold">Slate Cull</p>
        <p className="text-ink-soft text-sm text-pretty">
          {added
            ? `${photos(added)} culled in Slate Cull are in album selection. Photos you send later wait here until you add them.`
            : "Cull the day on your computer, then send the picks here for the couple to choose from. Paste the connection code in Slate Cull."}
        </p>
      </div>
      <ConnectionCodeButton />
    </div>
  );
}
