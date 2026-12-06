/**
 * Photos on the studio's own disk, read in the browser for ticking: nothing uploads until the
 * studio confirms. Pure helpers (grouping, RAW pairing, ticking) live here so they can be tested;
 * the folder handles come from `../media/uploads/sources`.
 */

import type { Picked } from "@/features/media/uploads/sources";
import { currentRegion } from "@/lib/region";

const WEB = /\.(jpe?g|png|webp)$/i;
const RAW = /\.(cr2|cr3|nef|arw|dng|raf|orf|rw2|pef|srw)$/i;

export type LocalPhoto = {
  /** Stable within one opened folder: sub-folder path + name. */
  key: string;
  name: string;
  folder: string; // "" = the opened folder itself
  size: number;
  picked: Picked;
};

export type LocalFolder = {
  photos: LocalPhoto[]; // web formats only: these can be shown and shared
  folders: { path: string; count: number }[];
  /** RAW files with a JPEG of the same name beside them (the JPEG is used). */
  pairedRaw: number;
  /** RAW files with no JPEG: a link can't show them, so they're left out. */
  rawOnly: string[];
  other: number;
};

function pathOf(p: Picked): string[] {
  return p.source?.kind === "dir" ? p.source.path.slice(0, -1) : relative(p.file);
}

/** `webkitRelativePath` is "Opened/Sub/IMG.jpg": drop the opened folder's own name and the file. */
function relative(file: File): string[] {
  const parts = (file.webkitRelativePath || "").split("/").filter(Boolean);
  return parts.slice(1, -1);
}

const stem = (name: string) => name.replace(/\.[^.]+$/, "").toLowerCase();

/** Sorts what was read from a folder into photos a link can show, by sub-folder. */
export function readFolder(picked: Picked[]): LocalFolder {
  const photos: LocalPhoto[] = [];
  const raws: { folder: string; name: string }[] = [];
  const webStems = new Set<string>();
  let other = 0;
  for (const p of picked) {
    const folder = pathOf(p).join("/");
    const name = p.file.name;
    if (WEB.test(name)) {
      photos.push({ key: `${folder}/${name}`, name, folder, size: p.file.size, picked: p });
      webStems.add(`${folder}/${stem(name)}`);
    } else if (RAW.test(name)) {
      raws.push({ folder, name });
    } else {
      other++;
    }
  }
  const rawOnly = raws.filter((r) => !webStems.has(`${r.folder}/${stem(r.name)}`)).map((r) => r.name);
  photos.sort(
    (a, b) =>
      a.folder.localeCompare(b.folder, "en", { numeric: true }) ||
      a.name.localeCompare(b.name, "en", { numeric: true }),
  );
  const counts = new Map<string, number>();
  for (const p of photos) counts.set(p.folder, (counts.get(p.folder) ?? 0) + 1);
  return {
    photos,
    folders: [...counts].map(([path, count]) => ({ path, count })),
    pairedRaw: raws.length - rawOnly.length,
    rawOnly,
    other,
  };
}

/**
 * Ticks or unticks one photo; with shift, every photo between the last one clicked and this one
 * takes this photo's new state (as in a file manager).
 */
export function toggle(
  ticked: ReadonlySet<string>,
  visible: readonly LocalPhoto[],
  key: string,
  anchor: string | null,
  range: boolean,
): Set<string> {
  const next = new Set(ticked);
  const on = !ticked.has(key);
  const keys = [key];
  if (range && anchor) {
    const a = visible.findIndex((p) => p.key === anchor);
    const b = visible.findIndex((p) => p.key === key);
    if (a >= 0 && b >= 0) {
      keys.length = 0;
      for (let i = Math.min(a, b); i <= Math.max(a, b); i++) keys.push(visible[i]!.key);
    }
  }
  for (const k of keys) {
    if (on) next.add(k);
    else next.delete(k);
  }
  return next;
}

export function plural(n: number, word: string, many = `${word}s`): string {
  return `${n.toLocaleString(currentRegion().locale)} ${n === 1 ? word : many}`;
}

/** The last day a link works (it ends at midnight after it), as YYYY-MM-DD in the studio's zone. */
export function lastDay(expiresAt: string): string {
  const { timeZone } = currentRegion();
  const at = new Date(Date.parse(expiresAt) - 1000);
  return new Intl.DateTimeFormat("en-CA", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(at);
}
