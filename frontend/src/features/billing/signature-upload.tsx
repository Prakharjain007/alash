"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { billingKeys } from "@/features/billing/api";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

const TYPES = ["image/png", "image/jpeg"] as const;
type SignatureType = (typeof TYPES)[number];
const MAX_BYTES = 1024 * 1024;

export function signatureFileError(file: { type: string; size: number }): string | null {
  if (!TYPES.includes(file.type as SignatureType)) return "Use a PNG or JPG image.";
  if (file.size > MAX_BYTES) return "The signature must be under 1 MB.";
  return null;
}

/**
 * The letterhead's signature image, printed above "Authorised signatory" on quotations, invoices,
 * receipts and booking PDFs. Saved straight away (signed upload, then confirm); not an e-signature.
 */
export function SignatureUpload({ profile }: { profile: S["ProfileOut"] }) {
  const qc = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [url, setUrl] = useState(profile.signature_url);
  const path = { profile_id: profile.id };

  async function done(saved: S["ProfileOut"], message: string) {
    setUrl(saved.signature_url);
    await qc.invalidateQueries({ queryKey: billingKeys.profiles });
    toast.success(message);
  }

  async function upload(file: File) {
    setError(null);
    const problem = signatureFileError(file);
    if (problem) return setError(problem);
    setBusy(true);
    try {
      const ticket = await call(
        api.POST("/api/v1/billing/profiles/{profile_id}/signature/upload", {
          params: { path },
          body: { content_type: file.type as SignatureType, size_bytes: file.size },
        }),
      );
      const put = await fetch(ticket.upload_url, {
        method: ticket.method,
        headers: ticket.headers,
        body: file,
      });
      if (!put.ok) throw new Error("upload failed");
      const saved = await call(
        api.PUT("/api/v1/billing/profiles/{profile_id}/signature", {
          params: { path },
          body: { key: ticket.key },
        }),
      );
      await done(saved, "Signature saved");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The upload didn't finish. Try again.");
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  async function remove() {
    setError(null);
    setBusy(true);
    try {
      const saved = await call(
        api.DELETE("/api/v1/billing/profiles/{profile_id}/signature", { params: { path } }),
      );
      await done(saved, "Signature removed");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't remove the signature.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-4">
      <div className="border-line bg-surface-sunken flex h-16 w-40 shrink-0 items-center justify-center overflow-hidden rounded-lg border">
        {url ? (
          // eslint-disable-next-line @next/next/no-img-element -- short-lived signed URL, not optimisable
          <img src={url} alt="Signature" className="size-full object-contain p-1" />
        ) : (
          <span className="text-ink-muted text-caption">No signature</span>
        )}
      </div>
      <div className="min-w-0 space-y-1.5">
        <input
          ref={input}
          type="file"
          accept={TYPES.join(",")}
          className="sr-only"
          id={`signature-file-${profile.id}`}
          aria-label="Signature image"
          onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])}
        />
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={busy}
            onClick={() => input.current?.click()}
          >
            {busy ? "Saving…" : url ? "Replace signature" : "Upload signature"}
          </Button>
          {url ? (
            <Button type="button" variant="ghost" size="sm" disabled={busy} onClick={remove}>
              Remove signature
            </Button>
          ) : null}
        </div>
        <p className="text-ink-muted text-caption">
          A scan on a plain background, PNG or JPG up to 1 MB. Printed above &ldquo;Authorised
          signatory&rdquo; on quotations, invoices, receipts and booking PDFs.
        </p>
        {error ? (
          <p role="alert" className="text-danger text-sm">
            {error}
          </p>
        ) : null}
      </div>
    </div>
  );
}
