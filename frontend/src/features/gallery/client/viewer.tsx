"use client";

import { ChevronLeft, ChevronRight, Download, RotateCw, Share2, X, ZoomIn, ZoomOut } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import type { S } from "@/features/studio-data";
import { cn } from "@/lib/utils";

import { MARK_ICON, MARK_LABEL, type Mark } from "./marks";

/*
 * The full-screen photo viewer, in its own chunk: the gallery grid paints without it, and it
 * loads while the visitor looks at the grid (see gallery-app.tsx), before the first tap.
 */

/** Light-on-dark controls inside the full-screen photo viewer. */
const ON_DARK = "text-white hover:bg-white/10 hover:text-white";

export type DownloadSize = "social" | "web" | "original";

/**
 * Download sizes, largest first. The server lists the ones this visitor may have (the studio's
 * download quality: the couple up to the original from Drive, guests up to 2048 px).
 */
const SIZE_OPTIONS: Record<DownloadSize, { label: string; help: string }> = {
  original: { label: "Full size", help: "The original, for printing and the album" },
  web: { label: "High quality", help: "2048 px, the sharpest copy here" },
  social: { label: "For Instagram and WhatsApp", help: "1080 px, quick to send" },
};

/** The phone-sized copy for most screens, the 2048 px copy for big ones. */
function viewerSrcSet(p: S["PublicPhoto"]) {
  return `${p.screen_url} 1280w, ${p.display_url} 2048w`;
}

/**
 * The full-screen photo. The grid's thumbnail (already cached) shows at once, stretched to fit,
 * until the sharp copy has loaded, so a swipe never shows a blank screen or the previous photo.
 */
function ViewerImage({
  photo,
  zoom,
  rotate,
  protect,
}: {
  photo: S["PublicPhoto"];
  zoom: number;
  rotate: number;
  protect: boolean;
}) {
  const [loaded, setLoaded] = useState(false);
  return (
    <>
      {!loaded && photo.thumb_url ? (
        // eslint-disable-next-line @next/next/no-img-element -- signed, watermarked thumbnail
        <img
          src={photo.thumb_url}
          alt=""
          aria-hidden
          draggable={false}
          className="pointer-events-none absolute inset-0 size-full object-contain select-none"
          style={{ transform: `rotate(${rotate}deg)` }}
        />
      ) : null}
      {/* eslint-disable-next-line @next/next/no-img-element -- signed, watermarked gallery image */}
      <img
        decoding="async"
        fetchPriority="high"
        src={photo.display_url ?? ""}
        srcSet={zoom > 1 || !photo.screen_url ? undefined : viewerSrcSet(photo)}
        sizes="100vw"
        alt={photo.filename}
        draggable={!protect}
        onLoad={() => setLoaded(true)}
        className={cn(
          "relative max-h-full max-w-full object-contain transition-transform select-none",
          protect && "pointer-events-none",
        )}
        style={{ transform: `scale(${zoom}) rotate(${rotate}deg)` }}
      />
    </>
  );
}

export function Viewer({
  photos,
  index,
  setIndex,
  meta,
  onPick,
  protect,
  onDownload,
  onShare,
  onNearEnd,
}: {
  photos: S["PublicPhoto"][];
  index: number;
  setIndex: (i: number | null) => void;
  meta: S["PublicGallery"];
  onPick: (photo: S["PublicPhoto"], mark: Mark | null, comment?: string) => Promise<void>;
  protect: boolean;
  onDownload: (photo: S["PublicPhoto"], size: DownloadSize) => void;
  onShare: (photo: S["PublicPhoto"]) => void;
  /** Called near the last loaded photo, to load the next page. */
  onNearEnd: () => void;
}) {
  const photo = photos[index];
  const [zoom, setZoom] = useState(1);
  const [rotate, setRotate] = useState(0);
  const [comment, setComment] = useState(photo?.my_comment ?? "");
  const touch = useRef<{ x: number; t: number } | null>(null);
  const lastTap = useRef(0);
  const selector = meta.me?.kind === "selector";
  const canPick = selector && meta.selection_open;
  const go = useCallback(
    (delta: number) => {
      const next = index + delta;
      if (next >= 0 && next < photos.length) {
        setIndex(next);
        setZoom(1);
        setRotate(0);
        setComment(photos[next]?.my_comment ?? "");
      }
    },
    [index, photos, setIndex],
  );
  // Warm the neighbours so a swipe shows the next photo straight away, and fetch the next page
  // before the last photo so swiping never hits a wall.
  useEffect(() => {
    for (const p of [photos[index + 1], photos[index - 1]]) {
      if (!p?.display_url) continue;
      const img = new Image();
      img.decoding = "async";
      img.sizes = "100vw";
      if (p.screen_url) img.srcset = viewerSrcSet(p);
      img.src = p.display_url;
    }
    if (index >= photos.length - 3) onNearEnd();
  }, [index, photos, onNearEnd]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "ArrowRight") go(1);
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "Escape") setIndex(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, setIndex]);
  if (!photo) return null;
  const toggle = (mark: Mark) => onPick(photo, photo.my_mark === mark ? null : mark);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`Photo ${index + 1} of ${photos.length}`}
      className="fixed inset-0 z-50 flex flex-col bg-black/95 text-white"
    >
      <div className="flex items-center justify-between gap-2 px-2 py-1 text-sm">
        <span className="pl-2 text-base tabular-nums">
          {index + 1} / {photos.length}
        </span>
        <div className="flex items-center">
          <Button
            size="icon"
            variant="ghost"
            className={cn("size-11", ON_DARK)}
            aria-label="Zoom out"
            onClick={() => setZoom((z) => Math.max(1, z - 0.5))}
          >
            <ZoomOut className="size-5" aria-hidden />
          </Button>
          <Button
            size="icon"
            variant="ghost"
            className={cn("size-11", ON_DARK)}
            aria-label="Zoom in"
            onClick={() => setZoom((z) => Math.min(4, z + 0.5))}
          >
            <ZoomIn className="size-5" aria-hidden />
          </Button>
          <Button
            size="icon"
            variant="ghost"
            className={cn("size-11", ON_DARK)}
            aria-label="Rotate"
            onClick={() => setRotate((r) => (r + 90) % 360)}
          >
            <RotateCw className="size-5" aria-hidden />
          </Button>
          {meta.can_download ? (
            <DropdownMenu>
              <DropdownMenuTrigger
                render={
                  <Button
                    size="icon"
                    variant="ghost"
                    className={cn("size-11", ON_DARK)}
                    aria-label="Download"
                  />
                }
              >
                <Download className="size-5" aria-hidden />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-60">
                {meta.download_sizes.map((size) => (
                  <DropdownMenuItem key={size} onClick={() => onDownload(photo, size)}>
                    <span>
                      <span className="block">{SIZE_OPTIONS[size].label}</span>
                      <span className="text-ink-muted text-caption block">{SIZE_OPTIONS[size].help}</span>
                    </span>
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
          ) : null}
          {!protect ? (
            <Button
              size="icon"
              variant="ghost"
              className={cn("size-11", ON_DARK)}
              aria-label="Share"
              onClick={() => onShare(photo)}
            >
              <Share2 className="size-5" aria-hidden />
            </Button>
          ) : null}
          <Button
            size="icon"
            variant="ghost"
            className={cn("size-11", ON_DARK)}
            aria-label="Close"
            onClick={() => setIndex(null)}
          >
            <X className="size-5" aria-hidden />
          </Button>
        </div>
      </div>
      <div
        className="relative flex flex-1 items-center justify-center overflow-auto"
        onTouchStart={(e) => {
          touch.current = { x: e.touches[0].clientX, t: Date.now() };
        }}
        onTouchEnd={(e) => {
          const start = touch.current;
          if (start && zoom === 1) {
            const dx = e.changedTouches[0].clientX - start.x;
            if (Math.abs(dx) > 50 && Date.now() - start.t < 600) go(dx < 0 ? 1 : -1);
          }
        }}
        onClick={() => {
          const now = Date.now();
          if (now - lastTap.current < 300 && canPick) void toggle("selected"); // double-tap selects
          lastTap.current = now;
        }}
        onContextMenu={(e) => protect && e.preventDefault()}
      >
        <ViewerImage key={photo.id} photo={photo} zoom={zoom} rotate={rotate} protect={protect} />
        <button
          type="button"
          aria-label="Previous photo"
          onClick={(e) => {
            e.stopPropagation();
            go(-1);
          }}
          className="absolute left-1 flex size-11 items-center justify-center rounded-full bg-black/40 hover:bg-black/60 sm:left-3"
        >
          <ChevronLeft className="size-6" aria-hidden />
        </button>
        <button
          type="button"
          aria-label="Next photo"
          onClick={(e) => {
            e.stopPropagation();
            go(1);
          }}
          className="absolute right-1 flex size-11 items-center justify-center rounded-full bg-black/40 hover:bg-black/60 sm:right-3"
        >
          <ChevronRight className="size-6" aria-hidden />
        </button>
      </div>
      {photo.others.length ? (
        <p className="text-caption px-4 pt-2 text-center text-white/75">
          {photo.others.map((o) => `${o.name}: ${MARK_LABEL[o.mark]}`).join(", ")}
        </p>
      ) : null}
      {canPick ? (
        <div className="space-y-2 px-3 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))]">
          <div
            className={cn(
              "mx-auto grid max-w-md gap-2",
              meta.marks.length === 3
                ? "grid-cols-3"
                : meta.marks.length === 2
                  ? "grid-cols-2"
                  : "grid-cols-1",
            )}
            role="group"
            aria-label="Your choice"
          >
            {meta.marks.map((m) => {
              const Icon = MARK_ICON[m];
              const on = photo.my_mark === m;
              return (
                <Button
                  key={m}
                  variant="outline"
                  aria-pressed={on}
                  className={cn(
                    "h-12 gap-1.5 text-sm",
                    on
                      ? "text-ink hover:text-ink border-white bg-white hover:bg-white/90"
                      : "border-white/30 bg-transparent text-white hover:bg-white/10 hover:text-white",
                  )}
                  onClick={() => toggle(m)}
                >
                  <Icon className="size-4" fill={on ? "currentColor" : "none"} aria-hidden />
                  {MARK_LABEL[m]}
                </Button>
              );
            })}
          </div>
          <form
            className="mx-auto flex max-w-md gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              void onPick(photo, photo.my_mark ?? null, comment);
            }}
          >
            <Input
              aria-label="Comment for the studio"
              placeholder="e.g. Remove the red cast in this one"
              value={comment}
              className="h-11 border-white/30 bg-transparent text-white placeholder:text-white/50"
              onChange={(e) => setComment(e.target.value)}
            />
            <Button
              type="submit"
              variant="outline"
              className="h-11 border-white/30 bg-transparent text-white hover:bg-white/10 hover:text-white"
            >
              Save note
            </Button>
          </form>
        </div>
      ) : null}
    </div>
  );
}
