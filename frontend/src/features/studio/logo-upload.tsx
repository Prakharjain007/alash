"use client";

import { useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

type Studio = components["schemas"]["StudioOut"];
const TYPES = ["image/png", "image/jpeg", "image/webp"] as const;
type LogoType = (typeof TYPES)[number];
const MAX_BYTES = 2 * 1024 * 1024;

/** Upload flow (STORAGE_DESIGN.md): ask for a signed URL, PUT the file straight to storage, confirm. */
export function LogoUpload({ studio, onUploaded }: { studio: Studio; onUploaded: (studio: Studio) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function upload(file: File) {
    setError(null);
    if (!TYPES.includes(file.type as LogoType)) return setError("Use a PNG, JPEG or WebP image.");
    if (file.size > MAX_BYTES) return setError("The logo must be under 2 MB.");
    setBusy(true);
    try {
      const ticket = await call(
        api.POST("/api/v1/studios/current/logo/upload", {
          body: { content_type: file.type as LogoType, size_bytes: file.size },
        }),
      );
      const put = await fetch(ticket.upload_url, {
        method: ticket.method,
        headers: ticket.headers,
        body: file,
      });
      if (!put.ok) throw new Error("upload failed");
      onUploaded(await call(api.PUT("/api/v1/studios/current/logo", { body: { key: ticket.key } })));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The upload didn't finish. Try again.");
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  return (
    <div className="flex items-center gap-4">
      <div className="border-line bg-surface-sunken flex size-20 shrink-0 items-center justify-center overflow-hidden rounded-lg border">
        {studio.logo_url ? (
          // eslint-disable-next-line @next/next/no-img-element -- short-lived signed URL, not optimisable
          <img src={studio.logo_url} alt={`${studio.name} logo`} className="size-full object-contain" />
        ) : (
          <span className="text-ink-soft text-2xl font-semibold" aria-hidden>
            {studio.name.slice(0, 1)}
          </span>
        )}
      </div>
      <div className="min-w-0 space-y-1.5">
        <input
          ref={input}
          type="file"
          accept={TYPES.join(",")}
          className="sr-only"
          id="logo-file"
          onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])}
        />
        <Button type="button" variant="outline" disabled={busy} onClick={() => input.current?.click()}>
          {busy ? "Uploading…" : studio.logo_url ? "Replace logo" : "Upload logo"}
        </Button>
        <p className="text-ink-muted text-caption">PNG, JPEG or WebP, up to 2 MB.</p>
        {error ? (
          <p role="alert" className="text-danger text-sm">
            {error}
          </p>
        ) : null}
      </div>
    </div>
  );
}
