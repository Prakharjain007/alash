"use client";

import { FileText } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

/**
 * The real server-rendered PDF of the invoice being edited, before it is saved. The API never lets
 * its PDFs be framed, so the file is fetched and shown from a local `blob:` copy (the web app's CSP
 * allows `blob:` frames). Nothing is saved and no invoice number is used up.
 */
export function InvoicePdfPreview({
  body,
  invoiceId,
  paused,
  className,
}: {
  body: S["InvoiceIn"];
  /** The invoice being revised; leave out for a new one. */
  invoiceId?: string;
  /** Why the preview can't be drawn yet (e.g. no client chosen). */
  paused?: string | null;
  className?: string;
}) {
  const key = JSON.stringify(body);
  const [shown, setShown] = useState<{ key: string; src: string } | null>(null);
  const [error, setError] = useState<{ key: string; message: string } | null>(null);
  // Every object URL made, so each can be released once it's no longer on screen.
  const urls = useRef<string[]>([]);

  useEffect(() => {
    if (paused) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      call(
        api.POST("/api/v1/billing/invoices/preview", {
          params: { query: { invoice_id: invoiceId ?? null } },
          body: JSON.parse(key) as S["InvoiceIn"],
          parseAs: "blob",
          signal: controller.signal,
        }),
      )
        .then((blob) => {
          const src = URL.createObjectURL(blob as Blob);
          urls.current.push(src);
          setShown({ key, src });
          setError(null);
        })
        .catch((e: unknown) => {
          if (controller.signal.aborted) return;
          setError({ key, message: e instanceof ApiError ? e.message : "The preview couldn't update." });
        });
    }, 600);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [key, invoiceId, paused]);

  // Release old previews once a newer one is showing, and all of them on leaving.
  useEffect(() => {
    const keep = shown?.src;
    urls.current = urls.current.filter((u) => {
      if (u === keep) return true;
      URL.revokeObjectURL(u);
      return false;
    });
  }, [shown]);
  useEffect(() => () => urls.current.forEach((u) => URL.revokeObjectURL(u)), []);

  const status = paused
    ? paused
    : error && error.key === key
      ? error.message
      : !shown
        ? "Drawing your invoice…"
        : shown.key === key
          ? "Up to date with your changes."
          : "Updating…";
  return (
    <div className={cn("flex min-h-0 flex-col gap-2", className)}>
      <p
        className={cn(
          "text-caption",
          error && error.key === key && !paused ? "text-danger" : "text-ink-soft",
        )}
        aria-live="polite"
      >
        {status}
      </p>
      {shown ? (
        <>
          {!paused && shown.key === key && (
            <a
              href={shown.src}
              target="_blank"
              rel="noreferrer"
              className="text-ink w-fit rounded-md px-2 py-2 text-sm font-medium underline underline-offset-4"
            >
              Open PDF in a new tab
            </a>
          )}
          <iframe
            title="Invoice preview"
            src={`${shown.src}#toolbar=0&navpanes=0&view=FitH`}
            className="border-line bg-surface min-h-0 w-full flex-1 rounded-lg border"
          />
        </>
      ) : (
        <div className="border-line bg-surface flex min-h-0 w-full flex-1 items-center justify-center rounded-lg border">
          <FileText className="text-ink-muted size-8" aria-hidden />
        </div>
      )}
    </div>
  );
}

/** A button that opens the live preview in a side sheet; it redraws as the form changes. */
export function InvoicePreviewSheet(props: Parameters<typeof InvoicePdfPreview>[0]) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button type="button" variant="outline" onClick={() => setOpen(true)}>
        <FileText data-icon="inline-start" aria-hidden />
        Preview PDF
      </Button>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="right" className="w-full data-[side=right]:w-full data-[side=right]:sm:max-w-3xl">
          <SheetHeader className="pb-0">
            <SheetTitle>Your invoice, as it prints</SheetTitle>
            <SheetDescription>
              The PDF your client gets, drawn from what you have typed so far.
            </SheetDescription>
          </SheetHeader>
          {open ? <InvoicePdfPreview {...props} className="flex-1 px-4 pb-4" /> : null}
        </SheetContent>
      </Sheet>
    </>
  );
}
