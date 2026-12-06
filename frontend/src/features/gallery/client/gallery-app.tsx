"use client";

import { useInfiniteQuery, useQuery, useQueryClient, type InfiniteData } from "@tanstack/react-query";
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Download,
  Heart,
  RotateCw,
  Share2,
  Star,
  X,
  ZoomIn,
  ZoomOut,
  Trash2,
  LockKeyhole,
} from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { PoweredBy } from "@/components/layout/brand";
import { StudioLinkIcons } from "@/components/shared/studio-links";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";
import { RegionProvider } from "@/lib/region";

import { FaceCrop } from "../studio-gallery-panel";
import { FamilyInvite } from "./family-invite";
import { RenewalOffer } from "./renewal-offer";
import { ClientDeliverables } from "@/features/bookings/deliverables";
import { pickingHint } from "./picking-hint";
import {
  ACCENT_BUTTON,
  BrandBar,
  CLIENT_CARD,
  ClientBackdrop,
  ClientLabel,
  EnquireButton,
  PrivateNote,
  ReviewCard,
  TAP,
  themeStyle,
  useInstagramPrompt,
  FollowCard,
} from "./shared";

type Mark = S["Mark"];

/** True for the gallery's own data, not the lists cached under the same key prefix. */
function isGallery(m: unknown): m is S["PublicGallery"] {
  return typeof m === "object" && m !== null && !Array.isArray(m) && "folders" in m && "code" in m;
}
type Page = S["PublicPhotoPage"];
const PAGE = 100;

/** Primary button on themed public pages: theme ink on theme background, so contrast holds in every theme. */
const PRIMARY = ACCENT_BUTTON;
/** Light-on-dark controls inside the full-screen photo viewer. */
const ON_DARK = "text-white hover:bg-white/10 hover:text-white";

/** `selectorToken` makes a personal selection link open as that person, whatever this browser saw before. */
function useMeta(code: string, selectorToken?: string | null) {
  return useQuery({
    queryKey: ["g", code, selectorToken ?? null],
    queryFn: () =>
      call(
        api.GET("/api/v1/g/{code}", {
          params: { path: { code }, query: { s: selectorToken ?? undefined } },
        }),
      ),
    retry: false,
  });
}

function AccessGate({
  meta,
  code,
  selectorToken,
}: {
  meta: S["PublicGallery"];
  code: string;
  selectorToken: string | null;
}) {
  const qc = useQueryClient();
  const [pin, setPin] = useState("");
  const [album, setAlbum] = useState("");
  const [date, setDate] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await call(
        api.POST("/api/v1/g/{code}/access", {
          params: { path: { code } },
          body:
            meta.access_mode === "pin"
              ? { pin, selector_token: selectorToken }
              : { album_code: album, shoot_date: date || null, selector_token: selectorToken },
        }),
      );
      await qc.invalidateQueries({ queryKey: ["g", code] });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't open the gallery.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <div
      className="relative isolate flex min-h-dvh flex-col text-[var(--g-ink)]"
      style={themeStyle(meta.theme)}
    >
      <ClientBackdrop />
      <header className="mx-auto flex w-full max-w-md flex-col items-center gap-3 px-5 pt-8">
        {meta.studio_logo_url ? (
          // eslint-disable-next-line @next/next/no-img-element -- signed logo URL
          <img
            decoding="async"
            src={meta.studio_logo_url}
            alt={meta.studio_name}
            className="h-12 max-w-[60%] object-contain"
          />
        ) : (
          <p className="text-subsection font-semibold">{meta.studio_name}</p>
        )}
        <StudioLinkIcons studioName={meta.studio_name} links={meta.studio_links} className="justify-center" />
      </header>
      <main
        id="main"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center px-5 pt-4 pb-12"
      >
        <form onSubmit={submit} className={cn(CLIENT_CARD, "space-y-6 px-6 py-8")}>
          <div className="space-y-2.5 text-center">
            <ClientLabel>{selectorToken ? "Album selection" : "Your gallery"}</ClientLabel>
            <p className="text-sm text-[var(--g-soft)]">Your photos from {meta.studio_name}</p>
            <h1 className="text-title font-semibold text-balance">{meta.title}</h1>
            <p className="text-sm text-[var(--g-soft)]">
              {meta.access_mode === "pin"
                ? "Enter the PIN to access your photos"
                : "Enter the album ID and the date of the first function"}
            </p>
          </div>
          {meta.expired ? (
            <p
              role="status"
              className="border-danger/30 bg-danger-subtle text-danger rounded-lg border px-4 py-3 text-sm"
            >
              This gallery has expired. Contact {meta.studio_name}.
            </p>
          ) : null}
          {meta.access_mode === "pin" ? (
            <div className="space-y-1.5">
              <Label htmlFor="pin">PIN</Label>
              <div className="relative">
                <LockKeyhole
                  className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-[#6b7280]"
                  aria-hidden
                />
                <Input
                  id="pin"
                  inputMode="numeric"
                  autoComplete="off"
                  autoFocus
                  value={pin}
                  maxLength={6}
                  className="h-12 bg-white pl-10 text-lg tracking-[0.35em] text-[#1b2340] tabular-nums"
                  onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
                />
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="album">Album ID</Label>
                <Input
                  id="album"
                  value={album}
                  autoComplete="off"
                  className="h-12 bg-white text-[#1b2340] uppercase"
                  onChange={(e) => setAlbum(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="date">Shoot date</Label>
                <Input
                  id="date"
                  type="date"
                  value={date}
                  className="h-12 bg-white text-[#1b2340]"
                  onChange={(e) => setDate(e.target.value)}
                />
              </div>
            </div>
          )}
          {error ? (
            <p role="alert" className="text-danger text-sm">
              {error}
            </p>
          ) : null}
          <Button type="submit" className={cn("h-12 w-full gap-2 text-base", PRIMARY)} disabled={busy}>
            {busy ? (
              "Opening…"
            ) : (
              <>
                Open gallery <ArrowRight className="size-4" aria-hidden />
              </>
            )}
          </Button>
        </form>
        <div className="mt-5">
          <PrivateNote />
        </div>
      </main>
      <PoweredBy className="mt-auto text-[var(--g-soft)]" whiteLabel={meta.white_label} />
    </div>
  );
}

function Countdown({ until }: { until: string }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 60_000);
    return () => clearInterval(t);
  }, []);
  const ms = new Date(until).getTime() - now;
  if (ms <= 0) return <span>Selection has closed</span>;
  const days = Math.floor(ms / 86_400_000);
  const hours = Math.floor((ms % 86_400_000) / 3_600_000);
  return <span>{days > 0 ? `${days} days ${hours} hours` : `${hours} hours`} left to choose</span>;
}

const MARK_LABEL: Record<Mark, string> = { selected: "Selected", important: "Important", removed: "Remove" };

const MARK_ICON: Record<Mark, typeof Heart> = { selected: Heart, important: Star, removed: Trash2 };

const MY_MARK: Record<Mark, string> = {
  selected: "My selected",
  important: "My important",
  removed: "My removed",
};

/** "Selected, Important or Remove", for the choices this gallery offers. */
function listMarks(marks: Mark[]) {
  const words = marks.map((m) => MARK_LABEL[m]);
  return words.length > 1 ? `${words.slice(0, -1).join(", ")} or ${words[words.length - 1]}` : words[0];
}

/** The viewer's own mark on a grid tile: icon + word, so it never relies on colour alone. */
function MarkBadge({ mark }: { mark: Mark | null | undefined }) {
  if (!mark) return null;
  const Icon = MARK_ICON[mark];
  return (
    <span
      className={cn(
        "text-caption pointer-events-none absolute top-1 left-1 inline-flex items-center gap-1 rounded-full py-0.5 pr-2 pl-1.5 font-medium shadow-sm",
        mark === "selected" && "bg-success text-white",
        mark === "important" && "bg-champagne text-ink",
        mark === "removed" && "bg-danger text-white",
      )}
    >
      <Icon className="size-3" fill="currentColor" aria-hidden />
      {MARK_LABEL[mark]}
    </span>
  );
}

type DownloadSize = "social" | "web" | "original";

/**
 * Download sizes, largest first. The server lists the ones this visitor may have (the studio's
 * download quality: the couple up to the original from Drive, guests up to 2048 px).
 */
const SIZE_OPTIONS: Record<DownloadSize, { label: string; help: string }> = {
  original: { label: "Full size", help: "The original, for printing and the album" },
  web: { label: "High quality", help: "2048 px, the sharpest copy here" },
  social: { label: "For Instagram and WhatsApp", help: "1080 px, quick to send" },
};

function Viewer({
  photos,
  index,
  setIndex,
  meta,
  onPick,
  protect,
  onDownload,
  onShare,
}: {
  photos: S["PublicPhoto"][];
  index: number;
  setIndex: (i: number | null) => void;
  meta: S["PublicGallery"];
  onPick: (photo: S["PublicPhoto"], mark: Mark | null, comment?: string) => Promise<void>;
  protect: boolean;
  onDownload: (photo: S["PublicPhoto"], size: DownloadSize) => void;
  onShare: (photo: S["PublicPhoto"]) => void;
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
        {/* eslint-disable-next-line @next/next/no-img-element -- signed, watermarked gallery image */}
        <img
          decoding="async"
          src={photo.display_url ?? ""}
          srcSet={
            zoom > 1 || !photo.screen_url
              ? undefined
              : `${photo.screen_url} 1280w, ${photo.display_url} 2048w`
          }
          sizes="100vw"
          alt={photo.filename}
          draggable={!protect}
          className={cn(
            "max-h-full max-w-full object-contain transition-transform select-none",
            protect && "pointer-events-none",
          )}
          style={{ transform: `scale(${zoom}) rotate(${rotate}deg)` }}
        />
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

function GalleryView({ meta, code }: { meta: S["PublicGallery"]; code: string }) {
  const qc = useQueryClient();
  const [folder, setFolder] = useState<string | null>(meta.folders[0]?.id ?? null);
  const [mark, setMark] = useState<Mark | "" | "favourites">("");
  const [person, setPerson] = useState<string | null>(null);
  const [naming, setNaming] = useState<string>("");
  const [open, setOpen] = useState<number | null>(null);
  const [confirmSubmit, setConfirmSubmit] = useState(false);
  const [hidden, setHidden] = useState(false);
  const selector = meta.me?.kind === "selector";
  const protect = meta.screenshot_protection;
  const prompt = useInstagramPrompt(meta.instagram_url);
  const people = useQuery({
    queryKey: ["g", code, "people"],
    queryFn: () => call(api.GET("/api/v1/g/{code}/people", { params: { path: { code } } })),
    enabled: selector,
  });
  const favs = useQuery({
    queryKey: ["g", code, "favourites"],
    queryFn: () => call(api.GET("/api/v1/g/{code}/favourites", { params: { path: { code } } })),
    enabled: selector,
  });
  const favSet = new Set(favs.data ?? []);
  const films = useQuery({
    queryKey: ["g", code, "videos"],
    queryFn: () => call(api.GET("/api/v1/g/{code}/videos", { params: { path: { code } } })),
    staleTime: 60 * 60_000, // the play links last a few hours
  });
  const key = ["g", code, "photos", folder, mark, person] as const;
  const photos = useInfiniteQuery({
    queryKey: key,
    enabled: Boolean(folder),
    initialPageParam: 0,
    queryFn: ({ pageParam }) =>
      call(
        api.GET("/api/v1/g/{code}/folders/{folder_id}/photos", {
          params: {
            path: { code, folder_id: folder! },
            query: {
              offset: pageParam,
              limit: PAGE,
              mark: mark && mark !== "favourites" ? mark : undefined,
              favourites: mark === "favourites" || undefined,
              person: person ?? undefined,
            },
          },
        }),
      ),
    getNextPageParam: (last, all) => (all.length * PAGE < last.total ? all.length * PAGE : undefined),
  });
  const items = photos.data?.pages.flatMap((p) => p.items) ?? [];

  useEffect(() => {
    if (!protect) return;
    const blur = () => setHidden(true);
    const show = () => setHidden(document.visibilityState !== "visible");
    const key = (e: KeyboardEvent) => {
      if (e.key === "PrintScreen") {
        setHidden(true);
        setTimeout(() => setHidden(false), 1500);
      }
    };
    window.addEventListener("blur", blur);
    window.addEventListener("focus", show);
    document.addEventListener("visibilitychange", show);
    window.addEventListener("keyup", key);
    return () => {
      window.removeEventListener("blur", blur);
      window.removeEventListener("focus", show);
      document.removeEventListener("visibilitychange", show);
      window.removeEventListener("keyup", key);
    };
  }, [protect]);

  async function toggleFavourite(photoId: string) {
    const on = !favSet.has(photoId);
    qc.setQueryData<string[]>(["g", code, "favourites"], (ids = []) =>
      on ? [...ids, photoId] : ids.filter((x) => x !== photoId),
    );
    try {
      await call(
        api.PUT("/api/v1/g/{code}/favourites/{photo_id}", {
          params: { path: { code, photo_id: photoId } },
          body: { on },
        }),
      );
      if (mark === "favourites") void qc.invalidateQueries({ queryKey: key });
    } catch (e) {
      void qc.invalidateQueries({ queryKey: ["g", code, "favourites"] });
      toast.error(e instanceof ApiError ? e.message : "Couldn't save your favourite.");
    }
  }

  async function selectFavourites() {
    try {
      const r = await call(api.POST("/api/v1/g/{code}/favourites/select", { params: { path: { code } } }));
      await qc.invalidateQueries({ queryKey: ["g", code] });
      toast.success(
        r.skipped
          ? `${r.picked} favourites selected. ${r.skipped} didn't fit your pick limit.`
          : `${r.picked} favourites selected for the album.`,
      );
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't select your favourites.");
    }
  }

  async function namePerson(personId: string) {
    try {
      await call(
        api.PUT("/api/v1/g/{code}/people/{person_id}", {
          params: { path: { code, person_id: personId } },
          body: { name: naming.trim() || null },
        }),
      );
      await qc.invalidateQueries({ queryKey: ["g", code, "people"] });
      toast.success(naming.trim() ? `Named ${naming.trim()}` : "Name removed");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't save the name.");
    }
  }

  async function pick(photo: S["PublicPhoto"], next: Mark | null, comment?: string) {
    try {
      const result = await call(
        api.PUT("/api/v1/g/{code}/picks/{photo_id}", {
          params: { path: { code, photo_id: photo.id } },
          body: comment === undefined ? { mark: next } : { mark: next, comment },
        }),
      );
      qc.setQueryData<InfiniteData<Page>>(
        key,
        (data) =>
          data && {
            ...data,
            pages: data.pages.map((p) => ({
              ...p,
              items: p.items.map((i) =>
                i.id === photo.id ? { ...i, my_mark: result.mark, my_comment: result.comment } : i,
              ),
            })),
          },
      );
      // Only the gallery itself: other queries under ["g", code] hold lists (photos, favourites, films).
      qc.setQueriesData<S["PublicGallery"]>({ queryKey: ["g", code] }, (m) =>
        isGallery(m) && m.me ? { ...m, me: { ...m.me, picked: result.picked } } : m,
      );
      if (comment !== undefined) toast.success("Note saved");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't save your choice.");
    }
  }

  async function download(photo: S["PublicPhoto"], size: DownloadSize) {
    if (size === "original") {
      // API file response (not a page): a plain link click starts the download.
      const link = document.createElement("a");
      link.href = `/api/v1/g/${code}/photos/${photo.id}/download?size=original`;
      link.click();
    } else {
      try {
        const r = (await call(
          api.GET("/api/v1/g/{code}/photos/{photo_id}/download", {
            params: { path: { code, photo_id: photo.id }, query: { size } },
          }),
        )) as { url?: string };
        if (r?.url) window.location.assign(r.url);
      } catch (e) {
        toast.error(e instanceof ApiError ? e.message : "Couldn't download.");
        return;
      }
    }
    prompt();
  }

  /**
   * Shares the photo itself through the phone's share sheet (WhatsApp, Instagram Story…) when the
   * gallery allows downloads and the phone can share files. Otherwise shares the gallery's plain
   * link: never the personal selection link, which carries the selector's token.
   */
  async function share(photo: S["PublicPhoto"]) {
    const link = `${window.location.origin}/g/${code}`;
    const text = `Photos from ${meta.title} by ${meta.studio_name}`;
    try {
      // The sharpest web copy this visitor may download (never the original: too big to share).
      const shareSize = meta.download_sizes.find((s) => s !== "original");
      if (shareSize && navigator.canShare) {
        const r = (await call(
          api.GET("/api/v1/g/{code}/photos/{photo_id}/download", {
            params: { path: { code, photo_id: photo.id }, query: { size: shareSize } },
          }),
        )) as { url?: string };
        const blob = r?.url ? await fetch(r.url).then((res) => (res.ok ? res.blob() : null)) : null;
        const file = blob
          ? new File(
              [blob],
              `${photo.filename.replace(/\.[^.]+$/, "")}.${blob.type.split("/")[1] || "jpg"}`,
              { type: blob.type },
            )
          : null;
        if (file && navigator.canShare({ files: [file] })) {
          await navigator.share({ files: [file], text });
          prompt();
          return;
        }
      }
      if (navigator.share) {
        await navigator.share({ title: meta.title, text, url: link });
        return;
      }
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") return; // closed the share sheet
    }
    window.open(`https://wa.me/?text=${encodeURIComponent(`${text}: ${link}`)}`, "_blank", "noopener");
  }

  async function submit() {
    try {
      const me = await call(api.POST("/api/v1/g/{code}/submit", { params: { path: { code } } }));
      qc.setQueriesData<S["PublicGallery"]>({ queryKey: ["g", code] }, (m) =>
        isGallery(m) ? { ...m, me, selection_open: false } : m,
      );
      toast.success("Thank you. The studio has your selection.");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't submit.");
    }
  }

  const me = meta.me;
  return (
    <div
      className={cn("relative isolate min-h-dvh text-[var(--g-ink)]", protect && "select-none")}
      style={themeStyle(meta.theme)}
      onContextMenu={(e) => protect && e.preventDefault()}
    >
      <ClientBackdrop />
      <header className="mx-auto max-w-6xl px-4 sm:px-6">
        <BrandBar
          name={meta.studio_name}
          logoUrl={meta.studio_logo_url}
          brandColor={meta.brand_color}
          actions={
            <EnquireButton
              studioName={meta.studio_name}
              className="border-[var(--g-line)] bg-[var(--g-surface)]/70 text-current backdrop-blur hover:bg-[var(--g-tint)] hover:text-current"
              post={(body) =>
                call(
                  api.POST("/api/v1/g/{code}/enquire", {
                    params: { path: { code } },
                    body: body as S["EnquiryIn"],
                  }),
                )
              }
            />
          }
        />
        {meta.cover_url ? (
          // eslint-disable-next-line @next/next/no-img-element -- signed cover URL
          <img
            decoding="async"
            src={meta.cover_url}
            alt=""
            className="h-56 w-full rounded-2xl bg-[var(--g-tint)] object-cover sm:h-96"
          />
        ) : null}
        <div
          className={cn(
            CLIENT_CARD,
            "relative space-y-2 px-5 pt-5 pb-4 sm:px-7",
            meta.cover_url ? "mx-3 -mt-10 sm:mx-8 sm:-mt-14" : "mt-3",
          )}
        >
          <ClientLabel>{me?.kind === "selector" ? "Album selection" : "Your gallery"}</ClientLabel>
          <h1 className="text-title font-semibold text-balance">{meta.title}</h1>
          <StudioLinkIcons
            studioName={meta.studio_name}
            links={meta.studio_links}
            className="pb-1 text-[var(--g-soft)]"
          />
          {me?.kind === "selector" ? (
            <>
              <p className="text-sm text-[var(--g-soft)]">
                Hi {me.name}.{" "}
                {me.submitted
                  ? "You've submitted your selection."
                  : meta.selection_open
                    ? `Tap a photo, then ${listMarks(meta.marks)}. Double-tap selects.`
                    : `Selection is closed. Ask ${meta.studio_name} to reopen it if you still need to choose.`}
              </p>
              {meta.selection_open && !me.submitted ? (
                <p className="text-sm text-[var(--g-soft)]">{pickingHint(me.pick_limit)}</p>
              ) : null}
              {me.is_primary ? (
                <FamilyInvite
                  code={code}
                  title={meta.title}
                  canAdd={meta.selection_open}
                  className="mt-1 border-[var(--g-line)] bg-transparent text-current hover:bg-[var(--g-tint)] hover:text-current"
                />
              ) : null}
            </>
          ) : meta.face_only ? (
            <p className="text-sm text-[var(--g-soft)]">
              This gallery shows guests only their own photos. Find yours with a selfie from the studio&apos;s
              guest link.
            </p>
          ) : (
            <div className="space-y-1 rounded-lg bg-[var(--g-tint)] px-4 py-3 text-sm">
              <p className="font-medium">This link is for viewing.</p>
              <p className="text-[var(--g-soft)]">
                Choosing photos for the album? Open the personal selection link {meta.studio_name} sent you on
                WhatsApp. It has your name on it.
              </p>
            </div>
          )}
        </div>
        {meta.highlights.length ? (
          <section aria-labelledby="g-highlights" className={cn("mt-5 transition", hidden && "blur-xl")}>
            <h2 id="g-highlights" className="text-subsection font-sans font-semibold">
              Highlights
            </h2>
            <ul className="-mx-4 mt-2 flex gap-2 overflow-x-auto px-4 pb-1 sm:-mx-6 sm:px-6">
              {meta.highlights.map((h, i) => (
                <li key={h.id} className="shrink-0">
                  <button
                    type="button"
                    onClick={() => setFolder(h.folder_id)}
                    aria-label={`Highlight ${i + 1}: open its folder`}
                    className="block overflow-hidden rounded-xl bg-[var(--g-tint)] focus-visible:outline-2"
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element -- signed image URL */}
                    <img
                      src={h.thumb_url ?? undefined}
                      alt=""
                      loading="lazy"
                      decoding="async"
                      className="h-28 w-auto object-cover sm:h-36"
                    />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ) : null}
        <nav aria-label="Folders" className="-mx-4 mt-5 overflow-x-auto px-4 sm:-mx-6 sm:px-6">
          <div className="flex w-max gap-2 pb-1">
            {meta.folders.map((f) => (
              <button
                key={f.id}
                type="button"
                aria-pressed={f.id === folder}
                onClick={() => setFolder(f.id)}
                className={cn(
                  "inline-flex h-11 shrink-0 items-center gap-2 rounded-full border px-4 text-sm font-medium whitespace-nowrap",
                  f.id === folder
                    ? "border-transparent bg-[var(--g-accent)] text-[var(--g-on-accent)]"
                    : "border-transparent bg-[var(--g-tint)] hover:border-[var(--g-accent)]/50",
                )}
              >
                {f.name} <span className="text-base tabular-nums opacity-70">{f.photo_count}</span>
              </button>
            ))}
          </div>
        </nav>
        {selector || (meta.can_download && folder) ? (
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2 py-3 text-sm">
            {selector ? (
              <label className="flex items-center gap-2">
                Show
                <select
                  className="native-select h-11 w-44 text-base sm:text-sm"
                  value={mark}
                  onChange={(e) => setMark(e.target.value as Mark | "" | "favourites")}
                >
                  <option value="">All photos</option>
                  <option value="favourites">My favourites ({favSet.size})</option>
                  {meta.marks.map((m) => (
                    <option key={m} value={m}>
                      {MY_MARK[m]}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}
            {selector && favSet.size > 0 && meta.selection_open ? (
              <Button
                type="button"
                variant="outline"
                className={cn(
                  TAP,
                  "border-[var(--g-accent)]/60 bg-transparent text-current hover:bg-[var(--g-tint)]",
                )}
                onClick={selectFavourites}
              >
                <Heart className="size-4" aria-hidden /> Select my favourites
              </Button>
            ) : null}
            {meta.can_download && folder ? (
              <ZipDownload code={code} folderId={folder} onStart={prompt} />
            ) : null}
            {selector && (people.data ?? []).length ? (
              <div
                className="-mx-4 flex w-[calc(100%+2rem)] items-center gap-2 overflow-x-auto px-4 py-1 sm:mx-0 sm:w-auto sm:px-0"
                role="group"
                aria-label="People"
              >
                {(people.data ?? []).slice(0, 20).map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    aria-pressed={person === p.id}
                    title={p.name ?? "Person"}
                    onClick={() => {
                      setPerson(person === p.id ? null : p.id);
                      setNaming(p.name ?? "");
                    }}
                    className={cn(
                      "size-11 shrink-0 overflow-hidden rounded-full ring-offset-2 ring-offset-[var(--g-bg)]",
                      person === p.id && "ring-2 ring-[var(--g-accent)]",
                    )}
                  >
                    <FaceCrop url={p.cover_url} box={p.cover_box} />
                  </button>
                ))}
              </div>
            ) : null}
            {selector && person && meta.me?.is_primary ? (
              <form
                className="flex w-full items-end gap-2 sm:w-auto"
                onSubmit={(e) => {
                  e.preventDefault();
                  void namePerson(person);
                }}
              >
                <div className="min-w-0 flex-1 space-y-1">
                  <Label htmlFor="person-name" className="text-caption text-[var(--g-soft)]">
                    Who is this?
                  </Label>
                  <Input
                    id="person-name"
                    className="h-11"
                    maxLength={120}
                    placeholder="e.g. Dadi"
                    value={naming}
                    onChange={(e) => setNaming(e.target.value)}
                  />
                </div>
                <Button type="submit" variant="outline" className={cn(TAP, "bg-transparent text-current")}>
                  Save name
                </Button>
              </form>
            ) : null}
          </div>
        ) : null}
      </header>
      <main
        id="main"
        tabIndex={-1}
        className={cn(
          "mx-auto max-w-6xl px-1 pt-2 transition sm:px-6",
          me?.kind === "selector" ? "pb-32" : "pb-16",
          hidden && "blur-xl",
        )}
      >
        {selector ? <ClientDeliverables code={code} /> : null}
        {selector ? <RenewalOffer code={code} /> : null}
        {meta.instagram_step ? (
          <div className="mb-6 px-3 sm:px-0">
            <FollowCard
              studioName={meta.studio_name}
              handle={meta.instagram_step.handle}
              url={meta.instagram_step.url}
              facebookUrl={meta.instagram_step.facebook_url}
            />
          </div>
        ) : null}
        {films.data?.length ? (
          <section aria-labelledby="films" className="mb-8 space-y-3 px-3 sm:px-0">
            <h2 id="films" className="font-display text-2xl font-semibold">
              Films
            </h2>
            <ul className="grid gap-4 md:grid-cols-2">
              {films.data.map((f) => (
                <li key={f.id} className="space-y-2">
                  <video
                    controls
                    preload="metadata"
                    playsInline
                    controlsList={f.download_url ? undefined : "nodownload"}
                    className="aspect-video w-full rounded-lg bg-black"
                    src={f.url}
                  >
                    <track kind="captions" />
                  </video>
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-medium">{f.title}</p>
                    {f.download_url ? (
                      <a href={f.download_url} className="text-sm underline underline-offset-4">
                        Save film
                      </a>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ) : null}
        {photos.isPending ? <p className="px-3 py-8 text-sm text-[var(--g-soft)]">Loading photos…</p> : null}
        {!photos.isPending && items.length === 0 ? (
          <p className="px-3 py-8 text-sm text-[var(--g-soft)]">
            {mark === "favourites"
              ? "No favourites in this folder yet. Tap the heart on a photo to keep it here, just for you."
              : mark || person
                ? "No photos match this filter."
                : "No photos here."}
          </p>
        ) : null}
        <ul className="grid grid-cols-3 gap-1 sm:grid-cols-4 sm:gap-1.5 lg:grid-cols-6">
          {items.map((p, i) => (
            <li
              key={p.id}
              className="relative aspect-square overflow-hidden rounded-sm bg-[var(--g-tint)] sm:rounded-md"
            >
              <button
                type="button"
                className="size-full"
                onClick={() => setOpen(i)}
                aria-label={`Open ${p.filename}`}
              >
                {/* eslint-disable-next-line @next/next/no-img-element -- signed thumbnail */}
                <img
                  decoding="async"
                  src={p.thumb_url ?? ""}
                  alt=""
                  loading="lazy"
                  draggable={!protect}
                  className={cn("size-full object-cover", p.my_mark === "removed" && "opacity-50")}
                />
              </button>
              <MarkBadge mark={p.my_mark} />
              {selector ? (
                <button
                  type="button"
                  aria-pressed={favSet.has(p.id)}
                  aria-label={
                    favSet.has(p.id)
                      ? `Remove ${p.filename} from favourites`
                      : `Add ${p.filename} to favourites`
                  }
                  onClick={() => toggleFavourite(p.id)}
                  className="absolute right-0.5 bottom-0.5 flex size-9 items-center justify-center rounded-full text-white drop-shadow"
                >
                  <Heart className="size-5" fill={favSet.has(p.id) ? "currentColor" : "none"} aria-hidden />
                </button>
              ) : null}
              {p.others.length ? (
                <span className="pointer-events-none absolute bottom-1 left-1 flex gap-0.5">
                  {p.others.map((o, k) => (
                    <span
                      key={k}
                      title={`${o.name}: ${MARK_LABEL[o.mark]}`}
                      className="size-2.5 rounded-full ring-1 ring-white"
                      style={{ background: o.color }}
                    />
                  ))}
                </span>
              ) : null}
            </li>
          ))}
        </ul>
        {photos.hasNextPage ? (
          <div className="mt-6 flex justify-center px-3">
            <Button
              variant="outline"
              className={cn(
                TAP,
                "w-full border-[var(--g-accent)]/60 bg-transparent text-current hover:bg-[var(--g-tint)] sm:w-auto",
              )}
              disabled={photos.isFetchingNextPage}
              onClick={() => photos.fetchNextPage()}
            >
              {photos.isFetchingNextPage ? "Loading…" : "Show more photos"}
            </Button>
          </div>
        ) : null}
        {items.length > 0 ? (
          <div className="mt-10 px-3 sm:px-0">
            <ReviewCard url={meta.review_url} studioName={meta.studio_name} />
          </div>
        ) : null}
        <PoweredBy className="text-[var(--g-soft)]" whiteLabel={meta.white_label} />
      </main>
      {me?.kind === "selector" ? (
        <div className="fixed inset-x-0 bottom-0 z-40 border-t border-[var(--g-line)] bg-[var(--g-surface)]/90 pb-[env(safe-area-inset-bottom)] shadow-[0_-16px_40px_-28px_rgb(0_0_0/0.45)] backdrop-blur-md">
          <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <div className="min-w-0 space-y-1">
              <span className="font-display block text-2xl leading-none tabular-nums" aria-live="polite">
                {me.picked}
                {me.pick_limit ? ` / ${me.pick_limit}` : ""}{" "}
                <span className="font-sans text-sm text-[var(--g-soft)]">picked</span>
              </span>
              {me.pick_limit ? (
                <div aria-hidden className="h-1.5 w-28 overflow-hidden rounded-full bg-[var(--g-tint)]">
                  <div
                    className="h-full rounded-full bg-[var(--g-accent)]"
                    style={{ width: `${Math.min(100, (me.picked / me.pick_limit) * 100)}%` }}
                  />
                </div>
              ) : null}
              <p className="text-caption truncate text-[var(--g-soft)]">
                {me.submitted ? (
                  "Selection submitted"
                ) : meta.selection_deadline ? (
                  <Countdown until={meta.selection_deadline} />
                ) : !meta.selection_open ? (
                  "Selection is closed"
                ) : me.pick_limit && me.picked >= me.pick_limit ? (
                  "You've reached your pick limit"
                ) : (
                  "Your picks save as you go"
                )}
              </p>
            </div>
            {meta.selection_open ? (
              <Button
                className={cn("h-12 gap-2 px-5 text-base", PRIMARY)}
                onClick={() => setConfirmSubmit(true)}
              >
                Submit selection <ArrowRight className="size-4" aria-hidden />
              </Button>
            ) : null}
          </div>
        </div>
      ) : null}
      {open !== null ? (
        <Viewer
          photos={items}
          index={open}
          setIndex={setOpen}
          meta={meta}
          onPick={pick}
          protect={protect}
          onDownload={download}
          onShare={(p) => void share(p)}
        />
      ) : null}
      <AlertDialog open={confirmSubmit} onOpenChange={setConfirmSubmit}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Submit {me?.picked ?? 0} photos?</AlertDialogTitle>
            <AlertDialogDescription>
              After submitting you can&apos;t change your picks unless the studio reopens selection.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep choosing</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                setConfirmSubmit(false);
                void submit();
              }}
            >
              Submit selection
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

export function GalleryApp({ code }: { code: string }) {
  const selectorToken = useSearchParams().get("s");
  const meta = useMeta(code, selectorToken);
  if (meta.isPending)
    return (
      <main
        id="main"
        tabIndex={-1}
        aria-busy="true"
        className="bg-paper text-ink-soft flex min-h-dvh items-center justify-center text-sm"
      >
        Opening gallery…
      </main>
    );
  if (meta.isError) {
    return (
      <main
        id="main"
        tabIndex={-1}
        className="bg-paper flex min-h-dvh items-center justify-center px-5 text-center"
      >
        <p role="alert" className="text-ink max-w-sm">
          {meta.error instanceof ApiError ? meta.error.message : "This gallery couldn't be opened."}
        </p>
      </main>
    );
  }
  // The studio's country sets the phone code in the family invite and selector forms.
  return (
    <RegionProvider country={meta.data.studio_country}>
      {meta.data.has_access ? (
        <OpenGallery meta={meta.data} code={code} />
      ) : (
        <AccessGate meta={meta.data} code={code} selectorToken={selectorToken} />
      )}
    </RegionProvider>
  );
}

/** The gallery. View-only visitors may also see the studio's optional "Follow us" card in it. */
function OpenGallery({ meta, code }: { meta: S["PublicGallery"]; code: string }) {
  return <GalleryView meta={meta} code={code} />;
}

const ZIP_POLL_MS = 2500;
const ZIP_GIVE_UP_MS = 5 * 60_000;

/**
 * "Download this folder": the server builds the ZIP in the background, so ask until it's ready,
 * then open its short-lived link (the browser downloads it straight from storage).
 */
function ZipDownload({ code, folderId, onStart }: { code: string; folderId: string; onStart: () => void }) {
  const [state, setState] = useState<"idle" | "preparing">("idle");
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  async function start() {
    onStart();
    setState("preparing");
    const giveUp = Date.now() + ZIP_GIVE_UP_MS;
    try {
      while (alive.current) {
        const zip = await call(
          api.GET("/api/v1/g/{code}/zip", { params: { path: { code }, query: { folder_id: folderId } } }),
        );
        if (zip.ready && zip.url) {
          window.location.assign(zip.url);
          break;
        }
        if (Date.now() > giveUp) {
          toast.error("The ZIP is taking longer than usual. Try again in a few minutes.");
          break;
        }
        await new Promise((resolve) => setTimeout(resolve, ZIP_POLL_MS));
      }
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't prepare the download. Try again.");
    } finally {
      if (alive.current) setState("idle");
    }
  }

  return (
    <button
      type="button"
      disabled={state === "preparing"}
      onClick={() => void start()}
      aria-live="polite"
      className="inline-flex h-11 items-center gap-2 rounded-lg border border-current/20 px-4 hover:bg-current/5 disabled:opacity-70"
    >
      <Download className="size-4" aria-hidden />
      {state === "preparing" ? "Preparing ZIP…" : "Download this folder"}
    </button>
  );
}
