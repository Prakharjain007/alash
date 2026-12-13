"use client";

import { ChevronLeft, ChevronRight, Download, FileDown, LockKeyhole, X } from "lucide-react";
import { PoweredBy } from "@/components/layout/brand";
import { useEffect, useRef, useState } from "react";

import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatBytes } from "@/features/media/drive-space";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

import { lastDay, plural } from "./local-photos";

type Share = S["PublicShare"];
type Photo = S["PublicSharePhoto"];
type SharedFile = S["PublicShareFile"];

/** The page a share link opens: the studio's photos to view and download. Light for phones on 4G. */
export function PublicShare({ code }: { code: string }) {
  const [share, setShare] = useState<Share | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    call(api.GET("/api/v1/public/shares/{code}", { params: { path: { code } } })).then(
      (s) => live && setShare(s),
      (e) =>
        live &&
        setProblem(
          e instanceof ApiError ? e.message : "This link couldn't be opened. Check your connection.",
        ),
    );
    return () => {
      live = false;
    };
  }, [code]);

  if (problem) {
    return (
      <Shell>
        <p className="text-ink mt-16 text-center" role="alert">
          {problem}
        </p>
      </Shell>
    );
  }
  if (!share) {
    return (
      <Shell>
        <p className="text-ink-soft mt-16 text-center text-sm">Opening…</p>
      </Shell>
    );
  }
  return (
    <Shell whiteLabel={share.white_label}>
      <header className="space-y-2 py-8 text-center sm:py-12">
        <p className="text-champagne-deep text-sm font-medium">{share.studio_name}</p>
        <h1 className="text-title font-semibold">{share.title}</h1>
        {share.message ? (
          <p className="text-ink-soft mx-auto max-w-prose whitespace-pre-line">{share.message}</p>
        ) : null}
        <p className="text-ink-muted text-caption">
          {share.photos && share.photos.length ? `${plural(share.photos.length, "photo")} · ` : ""}
          {share.files?.length ? `${plural(share.files.length, "file")} · ` : ""}
          Available until {formatDate(lastDay(share.expires_at))}
        </p>
      </header>
      {share.photos ? (
        <div className="space-y-8">
          {share.files?.length ? <Files files={share.files} /> : null}
          {share.photos.length || !share.files?.length ? <Photos photos={share.photos} /> : null}
        </div>
      ) : (
        <PinForm code={code} onOpen={setShare} />
      )}
    </Shell>
  );
}

function Shell({ children, whiteLabel }: { children: React.ReactNode; whiteLabel?: boolean }) {
  return (
    <main className="bg-paper text-ink flex min-h-dvh flex-col px-3 pb-6 sm:px-6">
      <div className="max-w-page mx-auto w-full flex-1">{children}</div>
      <PoweredBy className="text-ink-soft mt-10" whiteLabel={whiteLabel} />
    </main>
  );
}

function PinForm({ code, onOpen }: { code: string; onOpen: (s: Share) => void }) {
  const [pin, setPin] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  async function open() {
    setBusy(true);
    setError(undefined);
    try {
      onOpen(
        await call(
          api.POST("/api/v1/public/shares/{code}/open", { params: { path: { code } }, body: { pin } }),
        ),
      );
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't check the PIN. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      className="border-line bg-surface shadow-card mx-auto max-w-sm space-y-4 rounded-2xl border p-6"
      onSubmit={(e) => {
        e.preventDefault();
        void open();
      }}
    >
      <p className="text-ink flex items-center gap-2 font-medium">
        <LockKeyhole aria-hidden className="text-burgundy size-4" /> These photos need a PIN
      </p>
      <div className="space-y-1.5">
        <label htmlFor="share-pin" className="text-ink block text-sm font-medium">
          PIN
        </label>
        <Input
          id="share-pin"
          value={pin}
          inputMode="numeric"
          autoComplete="off"
          maxLength={8}
          className="h-11"
          aria-invalid={Boolean(error)}
          aria-describedby={error ? "share-pin-error" : undefined}
          onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
        />
        {error ? (
          <p id="share-pin-error" className="text-danger text-sm" role="alert">
            {error}
          </p>
        ) : null}
      </div>
      <Button type="submit" size="lg" className="w-full" disabled={busy || pin.length < 4}>
        Open photos
      </Button>
    </form>
  );
}

/** Files other than photos: each downloads straight from the studio's Google Drive. */
function Files({ files }: { files: SharedFile[] }) {
  return (
    <section aria-label="Files" className="mx-auto max-w-2xl">
      <ul className="border-line bg-surface shadow-card divide-line divide-y rounded-2xl border">
        {files.map((f) => (
          <li key={f.id} className="flex items-center gap-3 px-4 py-3 sm:px-5">
            <span className="bg-peacock-subtle text-peacock grid size-10 shrink-0 place-items-center rounded-lg">
              <FileDown aria-hidden className="size-4" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="text-ink block truncate text-sm font-medium">{f.filename}</span>
              <span className="text-ink-muted text-caption tabular-nums">{formatBytes(f.size_bytes)}</span>
            </span>
            <a
              href={f.download_url}
              target="_blank"
              rel="noreferrer"
              aria-label={`Download ${f.filename}`}
              className={buttonVariants({ variant: "outline", size: "lg" })}
            >
              <Download aria-hidden /> <span className="hidden sm:inline">Download</span>
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Photos({ photos }: { photos: Photo[] }) {
  const [open, setOpen] = useState<number | null>(null);
  if (photos.length === 0) {
    return <p className="text-ink-soft text-center">The studio is still adding photos. Check back soon.</p>;
  }
  return (
    <>
      <ul aria-label="Photos" className="grid grid-cols-2 gap-1.5 sm:grid-cols-3 sm:gap-2 lg:grid-cols-4">
        {photos.map((p, i) => (
          <li key={p.id}>
            <button
              type="button"
              aria-label={`Open photo ${i + 1}`}
              onClick={() => setOpen(i)}
              className="focus-visible:ring-ring/50 bg-surface-sunken block aspect-square w-full overflow-hidden rounded-lg outline-none focus-visible:ring-3"
            >
              {/* eslint-disable-next-line @next/next/no-img-element -- signed, already-sized thumbnail */}
              <img
                src={p.thumb_url}
                alt=""
                // The first screenful straight away, the rest as they scroll near.
                loading={i < 8 ? "eager" : "lazy"}
                decoding="async"
                className="size-full object-cover"
              />
            </button>
          </li>
        ))}
      </ul>
      {open !== null ? <Viewer photos={photos} index={open} onIndex={setOpen} /> : null}
    </>
  );
}

function Viewer({
  photos,
  index,
  onIndex,
}: {
  photos: Photo[];
  index: number;
  onIndex: (i: number | null) => void;
}) {
  const photo = photos[index]!;
  const prev = index > 0 ? index - 1 : null;
  const next = index < photos.length - 1 ? index + 1 : null;

  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.key === "Escape") onIndex(null);
      if (e.key === "ArrowLeft" && prev !== null) onIndex(prev);
      if (e.key === "ArrowRight" && next !== null) onIndex(next);
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [prev, next, onIndex]);
  // Warm the neighbours so the next photo is ready before the tap or swipe.
  useEffect(() => {
    for (const i of [next, prev]) {
      if (i === null) continue;
      const img = new Image();
      img.decoding = "async";
      img.src = photos[i]!.view_url;
    }
  }, [next, prev, photos]);
  const touch = useRef<{ x: number; t: number } | null>(null);

  const control = "bg-ink/70 text-paper hover:bg-ink/90 grid size-11 place-items-center rounded-full";
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`Photo ${index + 1} of ${photos.length}`}
      className="bg-ink fixed inset-0 z-50 flex flex-col"
    >
      <div className="flex items-center justify-between gap-2 p-3">
        <span className="text-paper/80 text-sm tabular-nums">
          {index + 1} / {photos.length}
        </span>
        <div className="flex gap-2">
          <a href={photo.download_url} download className={cn(buttonVariants({ size: "lg" }), "h-11")}>
            <Download aria-hidden /> Download
          </a>
          <button type="button" aria-label="Close" onClick={() => onIndex(null)} className={control}>
            <X aria-hidden className="size-5" />
          </button>
        </div>
      </div>
      <div
        className="relative min-h-0 flex-1"
        onTouchStart={(e) => {
          touch.current = { x: e.touches[0]!.clientX, t: Date.now() };
        }}
        onTouchEnd={(e) => {
          // A quick sideways swipe moves to the next or previous photo, as in the gallery.
          const start = touch.current;
          if (!start) return;
          const dx = e.changedTouches[0]!.clientX - start.x;
          if (Math.abs(dx) > 50 && Date.now() - start.t < 600) {
            const to = dx < 0 ? next : prev;
            if (to !== null) onIndex(to);
          }
        }}
      >
        {/* eslint-disable-next-line @next/next/no-img-element -- signed, sized on delivery */}
        <img
          key={photo.id}
          src={photo.view_url}
          alt={`Photo ${index + 1}`}
          decoding="async"
          // The cached thumbnail shows behind until the full photo arrives, never a blank screen.
          style={{ backgroundImage: `url("${photo.thumb_url}")` }}
          className="size-full bg-contain bg-center bg-no-repeat object-contain"
        />
        {prev !== null ? (
          <button
            type="button"
            aria-label="Previous photo"
            onClick={() => onIndex(prev)}
            className={cn(control, "absolute top-1/2 left-3 -translate-y-1/2")}
          >
            <ChevronLeft aria-hidden className="size-5" />
          </button>
        ) : null}
        {next !== null ? (
          <button
            type="button"
            aria-label="Next photo"
            onClick={() => onIndex(next)}
            className={cn(control, "absolute top-1/2 right-3 -translate-y-1/2")}
          >
            <ChevronRight aria-hidden className="size-5" />
          </button>
        ) : null}
      </div>
    </div>
  );
}
