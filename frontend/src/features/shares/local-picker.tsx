"use client";

import { Check, FolderOpen, History, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { FilterChips } from "@/components/shared/filter-chips";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { formatBytes } from "@/features/media/drive-space";
import {
  canRead,
  chooseFolder,
  dropHandles,
  readFolderHandle,
  withoutSource,
  type DirHandle,
  type Picked,
} from "@/features/media/uploads/sources";
import { filesFromDrop } from "@/features/media/folder-files";
import { cn } from "@/lib/utils";

import { LocalThumb } from "./local-thumb";
import { plural, readFolder, toggle, type LocalFolder, type LocalPhoto } from "./local-photos";
import { forgetFolder, recentFolders, rememberFolder, type RecentFolder } from "./recent-folders";

const PAGE = 120;
const ALL = "__all__";

/**
 * Studio Slate's own photo browser for a folder on this computer. The studio opens a folder once
 * (drop it here, or one browser prompt), sees previews made in the browser, and ticks the photos
 * to share. Nothing uploads until the page's own button says so.
 */
export function LocalPicker({ onChange }: { onChange: (photos: LocalPhoto[]) => void }) {
  const [folder, setFolder] = useState<{ name: string; data: LocalFolder } | null>(null);
  const [reading, setReading] = useState(false);
  const [ticked, setTicked] = useState<Set<string>>(new Set());
  const [anchor, setAnchor] = useState<string | null>(null);
  const [sub, setSub] = useState(ALL);
  const [onlyTicked, setOnlyTicked] = useState(false);
  const [shown, setShown] = useState(PAGE);

  function load(name: string, picked: Picked[]) {
    const data = readFolder(picked);
    setFolder({ name, data });
    setTicked(new Set());
    setAnchor(null);
    setSub(ALL);
    setOnlyTicked(false);
    setShown(PAGE);
    onChange([]);
    if (data.photos.length === 0) toast.error(`No JPEG, PNG or WebP photos in ${name}.`);
  }

  async function read(name: string, work: Promise<Picked[]>) {
    setReading(true);
    try {
      load(name, await work);
    } catch {
      toast.error("Couldn't read that folder. Try opening it again.");
    } finally {
      setReading(false);
    }
  }

  async function openHandle(handle: DirHandle) {
    await rememberFolder(handle);
    await read(handle.name, readFolderHandle(handle));
  }

  function change(next: Set<string>) {
    setTicked(next);
    onChange(folder ? folder.data.photos.filter((p) => next.has(p.key)) : []);
  }

  const visible = useMemo(() => {
    if (!folder) return [];
    return folder.data.photos.filter(
      (p) => (sub === ALL || p.folder === sub) && (!onlyTicked || ticked.has(p.key)),
    );
  }, [folder, sub, onlyTicked, ticked]);

  if (!folder) {
    return (
      <OpenFolder reading={reading} onHandle={openHandle} onFiles={(name, files) => void read(name, files)} />
    );
  }

  const { data } = folder;
  const tickedPhotos = data.photos.filter((p) => ticked.has(p.key));
  const bytes = tickedPhotos.reduce((sum, p) => sum + p.size, 0);
  const allVisibleTicked = visible.length > 0 && visible.every((p) => ticked.has(p.key));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="text-ink flex items-center gap-2 font-medium">
            <FolderOpen aria-hidden className="text-burgundy size-4 shrink-0" />
            <span className="truncate">{folder.name}</span>
          </p>
          <p className="text-ink-soft text-caption">
            {plural(data.photos.length, "photo")} on this computer. Previews are made here; nothing is
            uploaded yet.
          </p>
        </div>
        <Button variant="ghost" size="sm" onClick={() => setFolder(null)}>
          Open another folder
        </Button>
      </div>

      {data.rawOnly.length || data.pairedRaw ? (
        <p className="bg-info-subtle text-info rounded-lg px-4 py-3 text-sm" role="note">
          {data.pairedRaw
            ? `${plural(data.pairedRaw, "RAW file")} ${data.pairedRaw === 1 ? "has" : "have"} a JPEG beside it, so the JPEG is used. `
            : ""}
          {data.rawOnly.length
            ? `${plural(data.rawOnly.length, "RAW file")} without a JPEG ${data.rawOnly.length === 1 ? "is" : "are"} left out: a link shows JPEG, PNG or WebP. Export ${data.rawOnly.length === 1 ? "it" : "them"} first to share.`
            : ""}
        </p>
      ) : null}

      {data.folders.length > 1 ? (
        <FilterChips
          label="Sub-folders"
          value={sub}
          onChange={(v) => {
            setSub(v);
            setShown(PAGE);
          }}
          chips={[
            { value: ALL, label: "All", count: data.photos.length },
            ...data.folders.map((f) => ({ value: f.path, label: f.path || folder.name, count: f.count })),
          ]}
        />
      ) : null}

      <div className="border-line flex flex-wrap items-center gap-x-4 gap-y-2 border-y py-3">
        <p className="text-ink text-sm font-medium tabular-nums" aria-live="polite">
          {ticked.size
            ? `${plural(ticked.size, "photo")} ticked · ${formatBytes(bytes)}`
            : "Tick the photos to share"}
        </p>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-2">
            <Switch
              id="only-ticked"
              checked={onlyTicked}
              onCheckedChange={setOnlyTicked}
              disabled={!ticked.size}
            />
            <Label htmlFor="only-ticked" className="text-sm font-normal">
              Ticked only
            </Label>
          </div>
          <Button
            variant="outline"
            size="sm"
            disabled={!visible.length}
            onClick={() => {
              const next = new Set(ticked);
              for (const p of visible) {
                if (allVisibleTicked) next.delete(p.key);
                else next.add(p.key);
              }
              change(next);
            }}
          >
            {allVisibleTicked ? "Untick these" : `Tick all ${visible.length}`}
          </Button>
          {ticked.size ? (
            <Button variant="ghost" size="sm" onClick={() => change(new Set())}>
              Clear
            </Button>
          ) : null}
        </div>
      </div>

      <p className="text-ink-muted text-caption">Click to tick. Shift-click ticks every photo in between.</p>

      <ul aria-label="Photos in this folder" className="grid grid-cols-3 gap-2 sm:grid-cols-4 lg:grid-cols-6">
        {visible.slice(0, shown).map((p) => {
          const on = ticked.has(p.key);
          return (
            <li key={p.key}>
              <button
                type="button"
                aria-pressed={on}
                aria-label={`Tick ${p.name}`}
                onClick={(e) => {
                  change(toggle(ticked, visible, p.key, anchor, e.shiftKey));
                  setAnchor(p.key);
                }}
                className={cn(
                  "group focus-visible:ring-ring/50 block w-full rounded-lg text-left outline-none focus-visible:ring-3",
                )}
              >
                <span
                  className={cn(
                    "relative block overflow-hidden rounded-lg border transition-shadow",
                    on ? "border-oxblood ring-oxblood ring-2" : "border-line group-hover:border-burgundy",
                  )}
                >
                  <LocalThumb file={p.picked.file} className="aspect-square" />
                  <span
                    aria-hidden
                    className={cn(
                      "absolute top-1.5 left-1.5 grid size-6 place-items-center rounded-full border",
                      on
                        ? "bg-oxblood border-oxblood text-paper"
                        : "bg-surface/90 border-line-strong text-transparent",
                    )}
                  >
                    <Check className="size-3.5" />
                  </span>
                </span>
                <span className="text-ink-soft text-caption mt-1 block truncate">{p.name}</span>
              </button>
            </li>
          );
        })}
      </ul>
      {visible.length > shown ? (
        <div className="flex justify-center">
          <Button variant="outline" onClick={() => setShown((n) => n + PAGE)}>
            Show more ({plural(visible.length - shown, "photo")} left)
          </Button>
        </div>
      ) : null}
      {visible.length === 0 ? (
        <p className="text-ink-soft py-6 text-center text-sm">No photos to show here.</p>
      ) : null}
    </div>
  );
}

function OpenFolder({
  reading,
  onHandle,
  onFiles,
}: {
  reading: boolean;
  onHandle: (handle: DirHandle) => Promise<void>;
  onFiles: (name: string, files: Promise<Picked[]>) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [recent, setRecent] = useState<RecentFolder[]>([]);

  useEffect(() => {
    if (typeof indexedDB === "undefined") return;
    let live = true;
    void recentFolders().then((r) => live && setRecent(r));
    return () => {
      live = false;
    };
  }, []);

  async function choose() {
    const handle = await chooseFolder();
    if (handle === undefined)
      input.current?.click(); // browsers without folder handles
    else if (handle) await onHandle(handle);
  }

  async function reopenRecent(r: RecentFolder) {
    if (await canRead(r.handle, true)) await onHandle(r.handle);
    else toast.error(`Couldn't open ${r.name}. It may have moved: open it again.`);
  }

  return (
    <div className="space-y-4">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          const handles = dropHandles(e.dataTransfer);
          const first = e.dataTransfer.items[0]?.webkitGetAsEntry?.();
          const name = first?.name ?? "Dropped photos";
          onFiles(name, handles ?? filesFromDrop(e.dataTransfer).then(withoutSource));
        }}
        className={cn(
          "rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors",
          over ? "border-burgundy bg-champagne-subtle" : "border-line-strong bg-surface",
        )}
      >
        <FolderOpen aria-hidden className="text-burgundy mx-auto size-8" />
        <p className="text-ink mt-3 font-medium">
          {reading ? "Reading the folder…" : "Drop a folder here, or open one from this computer"}
        </p>
        <p className="text-ink-soft text-caption mx-auto mt-1 max-w-md">
          You&apos;ll see every photo in it, tick the ones to share, and only those upload. Your browser asks
          once to let Studio Slate read the folder.
        </p>
        <Button variant="outline" className="mt-4" disabled={reading} onClick={() => void choose()}>
          Open a folder
        </Button>
        <input
          ref={input}
          type="file"
          className="hidden"
          aria-label="Choose a folder"
          // @ts-expect-error -- non-standard, supported by every desktop browser
          webkitdirectory=""
          multiple
          onChange={(e) => {
            const files = Array.from(e.target.files ?? []);
            e.target.value = "";
            if (!files.length) return;
            const name = files[0]!.webkitRelativePath.split("/")[0] || "Chosen folder";
            onFiles(name, Promise.resolve(withoutSource(files)));
          }}
        />
      </div>

      {recent.length ? (
        <div>
          <p className="text-ink-soft mb-2 flex items-center gap-2 text-sm">
            <History aria-hidden className="size-4" /> Opened before on this computer
          </p>
          <ul aria-label="Recent folders" className="flex flex-wrap gap-2">
            {recent.map((r) => (
              <li key={r.name} className="border-line-strong bg-surface flex items-center rounded-lg border">
                <button
                  type="button"
                  disabled={reading}
                  onClick={() => void reopenRecent(r)}
                  className="text-ink hover:bg-surface-sunken focus-visible:ring-ring/50 flex h-10 items-center gap-2 rounded-l-lg px-3 text-sm outline-none focus-visible:ring-3"
                >
                  <FolderOpen aria-hidden className="text-burgundy size-4" />
                  {r.name}
                </button>
                <button
                  type="button"
                  aria-label={`Forget ${r.name}`}
                  onClick={() => {
                    void forgetFolder(r.name);
                    setRecent((all) => all.filter((x) => x.name !== r.name));
                  }}
                  className="text-ink-muted hover:text-ink hover:bg-surface-sunken focus-visible:ring-ring/50 grid h-10 w-9 place-items-center rounded-r-lg outline-none focus-visible:ring-3"
                >
                  <X aria-hidden className="size-4" />
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
