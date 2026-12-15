"use client";

import { useInfiniteQuery, useQuery, useQueryClient, type InfiniteData } from "@tanstack/react-query";
import { ArrowRight, Download, Heart, LockKeyhole } from "lucide-react";
import dynamic from "next/dynamic";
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { cn } from "@/lib/utils";
import { RegionProvider } from "@/lib/region";

import { FaceCrop } from "../face-crop";
import { ClientDeliverables } from "./client-deliverables";
import { FamilyInvite } from "./family-invite";
import { MARK_ICON, MARK_LABEL, type Mark } from "./marks";
import { RenewalOffer } from "./renewal-offer";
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
import type { DownloadSize } from "./viewer";

const loadViewer = () => import("./viewer");
const Viewer = dynamic(() => loadViewer().then((m) => m.Viewer), { ssr: false });

/** True for the gallery's own data, not the lists cached under the same key prefix. */
function isGallery(m: unknown): m is S["PublicGallery"] {
  return typeof m === "object" && m !== null && !Array.isArray(m) && "folders" in m && "code" in m;
}
type Page = S["PublicPhotoPage"];
const PAGE = 100;
/** Thumbnails in about the first screenful of the grid (3 columns on a phone). */
const EAGER_THUMBS = 12;

/** Primary button on themed public pages: theme ink on theme background, so contrast holds in every theme. */
const PRIMARY = ACCENT_BUTTON;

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
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = photos;
  const loadMore = useCallback(() => {
    if (hasNextPage && !isFetchingNextPage) void fetchNextPage();
  }, [hasNextPage, isFetchingNextPage, fetchNextPage]);
  // The next page starts loading a screen or two before the end of the grid, so scrolling
  // keeps going without a wait. The button below stays for keyboards and old browsers.
  const moreRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = moreRef.current;
    if (!el || !hasNextPage || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver((entries) => entries.some((e) => e.isIntersecting) && loadMore(), {
      rootMargin: "1200px 0px",
    });
    io.observe(el);
    return () => io.disconnect();
  }, [hasNextPage, loadMore]);

  // Load the photo viewer once the grid has painted and the phone is idle, so the first tap opens it at once.
  useEffect(() => {
    if (typeof window.requestIdleCallback !== "function") {
      const t = setTimeout(() => void loadViewer(), 1500);
      return () => clearTimeout(t);
    }
    const id = window.requestIdleCallback(() => void loadViewer(), { timeout: 4000 });
    return () => window.cancelIdleCallback(id);
  }, []);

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
      showError(e, "Couldn't save your favourite.");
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
      showError(e, "Couldn't select your favourites.");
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
      showError(e, "Couldn't save the name.");
    }
  }

  /** Latest request per photo, so a slow reply to an earlier tap never overwrites a newer one. */
  const pickSeq = useRef(new Map<string, number>());

  /**
   * Marks show at once (the tap must feel instant on a slow phone); the server's answer then
   * confirms them, or the old mark comes back with the reason (pick limit, selection closed).
   */
  async function pick(photo: S["PublicPhoto"], next: Mark | null, comment?: string) {
    const photosKey = key;
    const patchPhoto = (mark: Mark | null, note: string | null) =>
      qc.setQueryData<InfiniteData<Page>>(
        photosKey,
        (data) =>
          data && {
            ...data,
            pages: data.pages.map((p) => ({
              ...p,
              items: p.items.map((i) => (i.id === photo.id ? { ...i, my_mark: mark, my_comment: note } : i)),
            })),
          },
      );
    // Only the gallery itself: other queries under ["g", code] hold lists (photos, favourites, films).
    const patchPicked = (update: (picked: number) => number) =>
      qc.setQueriesData<S["PublicGallery"]>({ queryKey: ["g", code] }, (m) =>
        isGallery(m) && m.me ? { ...m, me: { ...m.me, picked: update(m.me.picked) } } : m,
      );
    const before = { mark: photo.my_mark ?? null, note: photo.my_comment ?? null };
    const counts = (m: Mark | null) => (m === "selected" || m === "important" ? 1 : 0);
    const delta = counts(next) - counts(before.mark);
    const seq = (pickSeq.current.get(photo.id) ?? 0) + 1;
    pickSeq.current.set(photo.id, seq);
    patchPhoto(next, comment === undefined ? before.note : comment || null);
    if (delta) patchPicked((n) => n + delta);
    try {
      const result = await call(
        api.PUT("/api/v1/g/{code}/picks/{photo_id}", {
          params: { path: { code, photo_id: photo.id } },
          body: comment === undefined ? { mark: next } : { mark: next, comment },
        }),
      );
      if (pickSeq.current.get(photo.id) === seq) {
        patchPhoto(result.mark ?? null, result.comment ?? null);
        patchPicked(() => result.picked);
      }
      if (comment !== undefined) toast.success("Note saved");
    } catch (e) {
      if (pickSeq.current.get(photo.id) === seq) {
        patchPhoto(before.mark, before.note);
        if (delta) patchPicked((n) => n - delta);
      }
      showError(e, "Couldn't save your choice.");
    }
  }

  async function download(photo: S["PublicPhoto"], size: DownloadSize) {
    // Every size comes back as a short-lived link; originals open straight from the studio's
    // Google Drive, so the full-size file never passes through our servers.
    try {
      const r = await call(
        api.GET("/api/v1/g/{code}/photos/{photo_id}/download", {
          params: { path: { code, photo_id: photo.id }, query: { size } },
        }),
      );
      if (r.url) window.location.assign(r.url);
    } catch (e) {
      showError(e, "Couldn't download.");
      return;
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
      showError(e, "Couldn't submit.");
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
            fetchPriority="high"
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
            {meta.can_download && selector ? (
              <DownloadMenu
                code={code}
                originals={meta.download_sizes.includes("original")}
                onStart={prompt}
              />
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
        {photos.isPending && folder ? (
          // Tiles in the grid's own shape while the page loads, so nothing jumps when photos arrive.
          <>
            <p role="status" className="sr-only">
              Loading photos…
            </p>
            <ul aria-hidden className="grid grid-cols-3 gap-1 sm:grid-cols-4 sm:gap-1.5 lg:grid-cols-6">
              {Array.from({
                length: Math.min(EAGER_THUMBS, meta.folders.find((f) => f.id === folder)?.photo_count ?? 0),
              }).map((_, i) => (
                <li key={i} className="aspect-square rounded-sm bg-[var(--g-tint)] sm:rounded-md" />
              ))}
            </ul>
          </>
        ) : null}
        {(!photos.isPending || !folder) && items.length === 0 ? (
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
                  // The first screenful loads straight away; the rest as they scroll near.
                  loading={i < EAGER_THUMBS ? "eager" : "lazy"}
                  fetchPriority={i < EAGER_THUMBS && !meta.cover_url ? "high" : undefined}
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
          <div ref={moreRef} className="mt-6 flex justify-center px-3">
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
          onNearEnd={loadMore}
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

const DownloadDialog = dynamic(() => import("./download-dialog").then((m) => m.DownloadDialog), {
  ssr: false,
});
const preloadDownload = () => void import("./download-dialog");

/** "Download…": the whole wedding, album picks or favourites, as web ZIPs or Drive originals. */
function DownloadMenu({
  code,
  originals,
  onStart,
}: {
  code: string;
  originals: boolean;
  onStart: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [wanted, setWanted] = useState(false); // mounted from the first open, so closing animates
  return (
    <>
      <button
        type="button"
        onPointerEnter={preloadDownload}
        onFocus={preloadDownload}
        onClick={() => {
          setWanted(true);
          setOpen(true);
        }}
        className="inline-flex h-11 items-center gap-2 rounded-lg border border-current/20 px-4 hover:bg-current/5"
      >
        <Download className="size-4" aria-hidden />
        Download…
      </button>
      {wanted ? (
        <DownloadDialog
          code={code}
          originals={originals}
          open={open}
          onOpenChange={setOpen}
          onStart={onStart}
        />
      ) : null}
    </>
  );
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
      showError(e, "Couldn't prepare the download. Try again.");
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
