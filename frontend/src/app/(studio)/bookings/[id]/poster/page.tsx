"use client";

import { Info, Pencil, Printer, ScanFace } from "lucide-react";
import { use, useEffect, useState } from "react";
import { toast } from "sonner";

import { PageHeader } from "@/components/layout/page";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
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
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useCan, useMe } from "@/features/auth/me-context";
import { useGallery, useUpdateGallery } from "@/features/gallery/api";
import {
  CLIENT_CARD,
  ClientBackdrop,
  ClientLabel,
  PrivateNote,
  themeStyle,
} from "@/features/gallery/client/shared";
import { ApiError } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

type Format = "a4" | "a5";

/** The poster's words. Studios can change them for this print; they are kept in this browser per booking. */
type Words = { eyebrow: string; title: string; heading: string; steps: boolean; code: boolean };

function useWords(id: string, title: string) {
  const key = `slate.poster.${id}`;
  const defaults: Words = {
    eyebrow: "Find your photos",
    title,
    heading: "Find yours with a selfie",
    steps: true,
    code: true,
  };
  const [words, setWords] = useState<Words>(defaults);
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(key);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- read once from browser storage after mount
      if (saved) setWords((w) => ({ ...w, ...(JSON.parse(saved) as Partial<Words>) }));
    } catch {
      /* a broken saved value just falls back to the defaults */
    }
  }, [key]);
  function update(next: Partial<Words>) {
    setWords((w) => {
      const merged = { ...w, ...next };
      window.localStorage.setItem(key, JSON.stringify(merged));
      return merged;
    });
  }
  function reset() {
    window.localStorage.removeItem(key);
    setWords(defaults);
  }
  return { words, update, reset };
}

/** Printable QR for the venue: an A4 poster for the entrance or an A5 card for each table. Guests
 * scan the QR or type the 6-digit event code. Only the poster itself prints. */
export default function PosterPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const gallery = useGallery(id);
  if (gallery.isPending) return <RowsSkeleton rows={4} />;
  if (gallery.isError) return <ErrorState error={gallery.error} onRetry={() => gallery.refetch()} />;
  return <Poster id={id} g={gallery.data} />;
}

function Poster({ id, g }: { id: string; g: NonNullable<ReturnType<typeof useGallery>["data"]> }) {
  const me = useMe();
  const can = useCan();
  const update = useUpdateGallery(id);
  const [format, setFormat] = useState<Format>("a4");
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState<"ai" | "publish" | null>(null);
  const { words, update: setWords, reset } = useWords(id, g.title);
  const card = format === "a5";
  const manage = can("media.manage");

  async function save(body: { ai_enabled?: boolean; published?: boolean }, done: string) {
    try {
      await update.mutateAsync(body);
      toast.success(done);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't save.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="space-y-6 print:hidden">
        <PageHeader
          back={{ href: `/bookings/${id}?tab=gallery`, label: "Back to the booking's gallery" }}
          eyebrow="Guest selfie search"
          title="QR poster"
          description="Print it for the entrance or the tables. Guests scan it, take a selfie and see only the photos they are in."
          actions={
            <>
              <Button variant="outline" onClick={() => setEditing((v) => !v)} aria-pressed={editing}>
                <Pencil data-icon="inline-start" aria-hidden /> {editing ? "Done editing" : "Edit words"}
              </Button>
              <Button onClick={() => window.print()}>
                <Printer data-icon="inline-start" aria-hidden />
                {card ? "Print table card" : "Print poster"}
              </Button>
            </>
          }
        />

        <div className="grid gap-4 lg:grid-cols-2">
          <section
            aria-label="Guest access"
            className="border-line bg-surface shadow-card space-y-4 rounded-2xl border p-5"
          >
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-1">
                <Label htmlFor="poster-ai" className="text-subsection text-ink font-semibold">
                  <ScanFace className="text-peacock size-4" aria-hidden /> Selfie search
                </Label>
                <p className="text-ink-soft text-sm">
                  {g.ai_enabled
                    ? "On for this event. Guests who scan can find their photos."
                    : "Off. Guests who scan will see a waiting page until you turn it on."}
                </p>
              </div>
              <Switch
                id="poster-ai"
                checked={g.ai_enabled}
                disabled={!manage || g.ai_enabled || update.isPending}
                onCheckedChange={(on) => on && setConfirming("ai")}
              />
            </div>
            {!g.published ? (
              <div className="border-line flex flex-wrap items-center justify-between gap-3 border-t pt-4">
                <p className="text-ink-soft text-sm">
                  <strong className="text-ink font-semibold">The gallery isn&apos;t shared yet.</strong> The
                  QR opens a waiting page until it is.
                </p>
                {manage ? (
                  <Button size="sm" variant="outline" onClick={() => setConfirming("publish")}>
                    Share the gallery
                  </Button>
                ) : null}
              </div>
            ) : null}
          </section>

          <section
            aria-label="About the event code"
            className="border-line bg-surface shadow-card flex gap-3 rounded-2xl border p-5"
          >
            <Info className="text-info mt-0.5 size-5 shrink-0" aria-hidden />
            <div className="space-y-1.5 text-sm">
              <p className="text-ink">
                <strong className="font-semibold">Event code {g.guest_code}</strong> is the number printed
                under the QR.
              </p>
              <p className="text-ink-soft">
                A guest whose camera can&apos;t scan opens the guest page and types it in to reach this
                wedding&apos;s selfie search. It is <strong className="text-ink">not the gallery PIN</strong>:
                it never opens the couple&apos;s full gallery or their selection, only each guest&apos;s own
                photos after a selfie.
              </p>
            </div>
          </section>
        </div>

        {editing ? (
          <section
            aria-label="Poster words"
            className="border-line bg-surface shadow-card grid gap-4 rounded-2xl border p-5 sm:grid-cols-3"
          >
            <div className="space-y-1.5">
              <Label htmlFor="poster-eyebrow">Small line on top</Label>
              <Input
                id="poster-eyebrow"
                value={words.eyebrow}
                maxLength={40}
                onChange={(e) => setWords({ eyebrow: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="poster-title">Title</Label>
              <Input
                id="poster-title"
                value={words.title}
                maxLength={60}
                onChange={(e) => setWords({ title: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="poster-heading">Line above the QR</Label>
              <Input
                id="poster-heading"
                value={words.heading}
                maxLength={40}
                onChange={(e) => setWords({ heading: e.target.value })}
              />
            </div>
            <div className="flex flex-wrap items-center gap-x-6 gap-y-3 sm:col-span-3">
              <div className="flex items-center gap-2">
                <Switch
                  id="poster-steps"
                  checked={words.steps}
                  onCheckedChange={(steps) => setWords({ steps })}
                />
                <Label htmlFor="poster-steps">Show the three steps</Label>
              </div>
              <div className="flex items-center gap-2">
                <Switch
                  id="poster-code"
                  checked={words.code}
                  onCheckedChange={(code) => setWords({ code })}
                />
                <Label htmlFor="poster-code">Show the event code</Label>
              </div>
              <Button variant="ghost" size="sm" className="ml-auto" onClick={reset}>
                Reset words
              </Button>
            </div>
          </section>
        ) : null}

        <Tabs value={format} onValueChange={(v) => setFormat(v as Format)}>
          <TabsList aria-label="Print size">
            <TabsTrigger value="a4">A4 poster</TabsTrigger>
            <TabsTrigger value="a5">A5 table card</TabsTrigger>
          </TabsList>
        </Tabs>
      </div>

      {/* The printer gets the paper size; the page is one sheet with no browser margins. */}
      <style>{`@page { size: ${card ? "A5" : "A4"}; margin: 0; }`}</style>
      {/* The poster wears the event's gallery theme, like the guest pages it leads to. `print-target`
          makes it the only thing on the printed page (globals.css). */}
      <article
        style={{ ...themeStyle(g.theme), printColorAdjust: "exact", WebkitPrintColorAdjust: "exact" }}
        className={cn(
          "print-target relative isolate mx-auto flex aspect-[1/1.414] flex-col items-center justify-between overflow-hidden rounded-2xl border border-[var(--g-line)] text-center text-[var(--g-ink)] print:max-w-none print:rounded-none print:border-0",
          card ? "max-w-md px-7 py-8" : "max-w-xl px-10 py-12",
        )}
      >
        <ClientBackdrop contained />
        <div className="space-y-2">
          {words.eyebrow ? <ClientLabel>{words.eyebrow}</ClientLabel> : null}
          <p className="text-[var(--g-soft)]">{me.active_studio?.name}</p>
          <h2
            className={cn(
              "font-semibold text-balance",
              card ? "font-display text-2xl" : "font-display text-title",
            )}
          >
            {words.title || g.title}
          </h2>
        </div>
        <div className={cn(CLIENT_CARD, card ? "space-y-3 px-6 py-5" : "space-y-4 px-8 py-7")}>
          {words.heading ? (
            <h3 className={cn("font-display font-semibold", card ? "text-xl" : "text-2xl")}>
              {words.heading}
            </h3>
          ) : null}
          {/* eslint-disable-next-line @next/next/no-img-element -- generated QR SVG from the API */}
          <img
            src={`/api/v1/galleries/orders/${id}/qr.svg?target=guest`}
            alt="QR code for the guest photo link"
            className={cn("mx-auto rounded-xl bg-white p-3", card ? "size-44" : "size-60")}
          />
          {words.steps ? (
            <ol className="mx-auto max-w-xs space-y-0.5 text-left text-sm text-[var(--g-soft)]">
              <li>1. Scan with your phone camera</li>
              <li>2. Agree and take a quick selfie</li>
              <li>3. See and save the photos you&apos;re in</li>
            </ol>
          ) : null}
          {words.code ? (
            <>
              <p className="text-sm text-[var(--g-soft)]">No camera app? Open the link and enter</p>
              <p
                className={cn(
                  "font-display font-semibold tracking-[0.2em] tabular-nums",
                  card ? "text-4xl" : "text-5xl",
                )}
              >
                {g.guest_code}
              </p>
            </>
          ) : null}
        </div>
        <PrivateNote>Your selfie is used only to find your photos and is deleted right after</PrivateNote>
      </article>

      <AlertDialog open={confirming !== null} onOpenChange={(open) => !open && setConfirming(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {confirming === "ai" ? "Turn on selfie search?" : "Share the gallery?"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {confirming === "ai"
                ? "Faces in this wedding's photos will be indexed so guests can find themselves. Every guest agrees to a consent note first, selfies are deleted right after matching, and the face data is deleted when the gallery expires."
                : "The gallery links start working for everyone you have sent them to, including this QR."}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Not now</AlertDialogCancel>
            <AlertDialogAction
              onClick={() =>
                void (confirming === "ai"
                  ? save({ ai_enabled: true }, "Selfie search is on")
                  : save({ published: true }, "Gallery shared"))
              }
            >
              {confirming === "ai" ? "Turn on" : "Share"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
