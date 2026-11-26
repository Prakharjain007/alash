import { CheckCircle2, CloudUpload, FolderClosed, Heart, ScanFace, ShieldCheck, Star, X } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

import type { DrawnScreen } from "./content";

/**
 * Product screens drawn in code for the photo-led views (CLAUDE.md hard rule 1: we never
 * screenshot pages that can show wedding photos). Photos are neutral parchment tiles.
 * Purely illustrative, so the whole screen is one labelled image for assistive tech.
 */

const LABELS: Record<DrawnScreen, string> = {
  upload: "Upload screen: folders per function, with web copies ready and originals saved to Drive",
  gallery: "Client gallery with a grid of photos and the studio's watermark",
  selection: "Selection on a phone: a photo with Selected, Important and Remove buttons and a pick counter",
  "guest-phone": "Guest page on a phone: consent, then a selfie check, then the guest's photos",
  people: "People view: the event's guests grouped by face, with photo counts",
};

export function DrawnScreenView({ drawn }: { drawn: DrawnScreen }) {
  return (
    <div role="img" aria-label={LABELS[drawn]} className="bg-paper text-ink select-none">
      {drawn === "upload" && <UploadScreen />}
      {drawn === "gallery" && <GalleryScreen />}
      {drawn === "selection" && <SelectionScreen />}
      {drawn === "guest-phone" && <GuestScreen />}
      {drawn === "people" && <PeopleScreen />}
    </div>
  );
}

/** A photo stand-in: parchment with a frame number, never an image. */
export function Tile({ label, className }: { label?: string; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "bg-surface-sunken border-line relative block aspect-[4/5] overflow-hidden rounded-md border",
        className,
      )}
    >
      {label ? (
        <span className="text-ink-muted text-caption absolute bottom-1.5 left-2 tabular-nums">{label}</span>
      ) : null}
    </span>
  );
}

function UploadScreen() {
  const folders = [
    { name: "Haldi", count: 412, drive: true },
    { name: "Sangeet", count: 968, drive: true },
    { name: "Wedding", count: 1530, drive: false },
    { name: "Reception", count: 744, drive: false },
  ];
  return (
    <div className="grid gap-5 p-5 sm:p-7 md:grid-cols-[minmax(0,1fr)_14rem]">
      <div>
        <p className="font-display text-2xl font-semibold">Priya &amp; Arjun</p>
        <p className="text-ink-muted text-caption mt-1">Photos by function</p>
        <ul className="border-line bg-surface divide-line mt-4 divide-y overflow-hidden rounded-xl border">
          {folders.map((f) => (
            <li key={f.name} className="flex items-center gap-3 px-4 py-3 text-sm">
              <FolderClosed aria-hidden className="text-champagne-deep size-4 shrink-0" />
              <span className="flex-1 font-medium">{f.name}</span>
              <span className="text-ink-muted tabular-nums">{f.count.toLocaleString("en-IN")}</span>
              {f.drive ? (
                <Badge variant="success">Saved to Drive</Badge>
              ) : (
                <Badge variant="info">Sending to Drive</Badge>
              )}
            </li>
          ))}
        </ul>
      </div>
      <div className="border-line-strong bg-surface flex flex-col items-center justify-center gap-2 rounded-xl border border-dashed p-6 text-center">
        <CloudUpload aria-hidden className="text-burgundy size-7" />
        <p className="text-sm font-medium">Drop photos here</p>
        <p className="text-ink-muted text-caption">Originals go to your Google Drive</p>
      </div>
    </div>
  );
}

function GalleryScreen() {
  return (
    <div className="p-5 sm:p-7">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="font-display text-2xl font-semibold">Priya &amp; Arjun</p>
          <p className="text-ink-muted text-caption mt-1">Sangeet</p>
        </div>
        <span className="text-ink-soft border-line bg-surface text-caption rounded-full border px-3 py-1">
          Pick 312 of 400 before 12 Jan
        </span>
      </div>
      <div className="mt-5 grid grid-cols-3 gap-2 sm:grid-cols-4 lg:grid-cols-5">
        {Array.from({ length: 15 }, (_, i) => (
          <Tile
            key={i}
            label={`DSC ${String(2041 + i)}`}
            className={i % 7 === 2 ? "ring-burgundy ring-2" : ""}
          />
        ))}
      </div>
    </div>
  );
}

function SelectionScreen() {
  return (
    <div className="flex h-full flex-col p-4">
      <p className="text-ink-muted text-caption">Sangeet, photo 48 of 968</p>
      <Tile label="DSC 2088" className="mt-3 aspect-[3/4] w-full" />
      <div className="text-caption mt-4 grid grid-cols-3 gap-2">
        <span className="bg-oxblood text-paper flex flex-col items-center gap-1 rounded-lg py-2.5">
          <Heart aria-hidden className="size-4" />
          Selected
        </span>
        <span className="border-line-strong flex flex-col items-center gap-1 rounded-lg border py-2.5">
          <Star aria-hidden className="size-4" />
          Important
        </span>
        <span className="border-line-strong flex flex-col items-center gap-1 rounded-lg border py-2.5">
          <X aria-hidden className="size-4" />
          Remove
        </span>
      </div>
      <p className="text-ink-soft text-caption mt-4 text-center tabular-nums">312 of 400 picks used</p>
    </div>
  );
}

function GuestScreen() {
  return (
    <div className="flex h-full flex-col gap-4 p-4">
      <p className="font-display text-xl font-semibold">Find your photos</p>
      <div className="border-line bg-surface rounded-xl border p-3">
        <p className="flex items-center gap-2 text-sm font-medium">
          <ShieldCheck aria-hidden className="text-success size-4" />
          Your selfie is deleted after the search
        </p>
        <p className="text-ink-muted text-caption mt-1">We only look inside this wedding&apos;s photos.</p>
      </div>
      <div className="border-burgundy mx-auto grid size-28 place-items-center rounded-full border-2 border-dashed">
        <ScanFace aria-hidden className="text-burgundy size-10" />
      </div>
      <p className="text-ink-soft text-caption text-center">Blink, then turn your head slightly</p>
      <div className="mt-auto grid grid-cols-3 gap-1.5">
        {Array.from({ length: 6 }, (_, i) => (
          <Tile key={i} />
        ))}
      </div>
    </div>
  );
}

function PeopleScreen() {
  const people = [12, 41, 8, 27, 19, 33, 6, 15];
  return (
    <div className="p-5 sm:p-7">
      <div className="flex items-center justify-between gap-3">
        <p className="font-display text-2xl font-semibold">People</p>
        <Badge variant="success">
          <CheckCircle2 aria-hidden />
          Faces found on originals
        </Badge>
      </div>
      <ul className="mt-5 grid grid-cols-4 gap-4 sm:grid-cols-8 md:grid-cols-4 lg:grid-cols-8">
        {people.map((n, i) => (
          <li key={i} className="flex flex-col items-center gap-1.5">
            <span
              aria-hidden
              className="bg-surface-sunken border-line block size-12 rounded-full border sm:size-14"
            />
            <span className="text-ink-muted text-caption tabular-nums">{n} photos</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
