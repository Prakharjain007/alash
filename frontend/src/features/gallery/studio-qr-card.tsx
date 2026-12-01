"use client";

import { useQuery } from "@tanstack/react-query";
import { Copy, Download } from "lucide-react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

/**
 * The studio's one QR code: print it once (studio counter, standee, business card) and guests
 * pick their event from the events the studio listed. Each event is opted in from its gallery.
 */
export function StudioQrCard() {
  const qr = useQuery({
    queryKey: ["studio-qr"],
    queryFn: () => call(api.GET("/api/v1/studio-qr")),
  });
  if (qr.isPending) return <RowsSkeleton rows={2} />;
  if (qr.isError) return <ErrorState error={qr.error} onRetry={() => qr.refetch()} />;
  const { url, events_listed: listed } = qr.data;
  return (
    <Panel className="grid gap-6 lg:grid-cols-[auto_minmax(0,1fr)] lg:items-center">
      {/* eslint-disable-next-line @next/next/no-img-element -- generated QR SVG from the API */}
      <img
        src="/api/v1/studio-qr/qr.svg"
        alt="Your studio's QR code"
        className="border-line mx-auto size-44 rounded-xl border bg-white p-2"
      />
      <div className="space-y-4">
        <p className="text-ink-soft text-sm">
          One code for every wedding. Guests scan it, type the couple&apos;s name to find their event, and
          find their photos with a selfie. Right now{" "}
          <span className="text-ink font-medium">
            {listed} {listed === 1 ? "event is" : "events are"}
          </span>{" "}
          listed. Add an event from its booking: Gallery, Gallery settings, Guest selfie search, &ldquo;List
          on your studio QR&rdquo;.
        </p>
        <p className="text-ink bg-surface-sunken rounded-lg px-3 py-2 text-sm break-all">{url}</p>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            onClick={() => void navigator.clipboard.writeText(url).then(() => toast.success("Link copied"))}
          >
            <Copy className="size-4" aria-hidden /> Copy link
          </Button>
          <a
            href="/api/v1/studio-qr/qr.svg"
            download="studio-qr.svg"
            className={buttonVariants({ variant: "outline" })}
          >
            <Download className="size-4" aria-hidden /> Download QR
          </a>
        </div>
      </div>
    </Panel>
  );
}
