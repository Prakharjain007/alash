/**
 * Where an upload's file comes from, and how to open it again after a reload or a restart.
 *
 * Chrome and Edge (desktop) give file and folder *handles* through their pickers and drag-and-drop.
 * Handles can be saved in IndexedDB and reopened later after one permission click, so an unfinished
 * upload continues without choosing the files again. Other browsers only give `File` objects, which
 * die with the page: there the studio picks the same files or folder again and they're matched by
 * name, size and date. File bytes are never copied into the browser's storage (a wedding is tens of GB).
 */

import { isPhotoFile } from "../folder-files";

// File System Access API: not in TypeScript's DOM types (Chromium only), so the bits we use.
type Permission = "granted" | "denied" | "prompt";
type HandleWithPermission = {
  queryPermission?(o: { mode: "read" }): Promise<Permission>;
  requestPermission?(o: { mode: "read" }): Promise<Permission>;
};
export type FileHandle = HandleWithPermission & {
  kind: "file";
  name: string;
  getFile(): Promise<File>;
};
export type DirHandle = HandleWithPermission & {
  kind: "directory";
  name: string;
  values(): AsyncIterable<FileHandle | DirHandle>;
  getDirectoryHandle(name: string): Promise<DirHandle>;
  getFileHandle(name: string): Promise<FileHandle>;
};
type PickerWindow = Window & {
  showOpenFilePicker?(o: unknown): Promise<FileHandle[]>;
  showDirectoryPicker?(o?: unknown): Promise<DirHandle>;
};
type ItemWithHandle = DataTransferItem & { getAsFileSystemHandle?(): Promise<FileHandle | DirHandle | null> };

/** A file handle, or a folder handle plus the path inside it (one permission covers the whole folder). */
export type Source = { kind: "file"; handle: FileHandle } | { kind: "dir"; root: DirHandle; path: string[] };
export type Picked = { file: File; source: Source | null };

const picker = (): PickerWindow | null => (typeof window === "undefined" ? null : (window as PickerWindow));

/** True where uploads can reopen their files after a reload (Chrome/Edge desktop). */
export function canReopenFiles(): boolean {
  const w = picker();
  return Boolean(w?.showOpenFilePicker && w.showDirectoryPicker);
}

/** Same file = same name, size and last-modified time (bytes can't be compared without reading them). */
export function fingerprint(f: { name: string; size: number; lastModified: number }): string {
  return `${f.name}\u0000${f.size}\u0000${f.lastModified}`;
}

async function walk(root: DirHandle, dir: DirHandle, path: string[], out: Picked[]): Promise<void> {
  for await (const entry of dir.values()) {
    if (entry.kind === "file") {
      if (!isPhotoFile(entry)) continue;
      out.push({ file: await entry.getFile(), source: { kind: "dir", root, path: [...path, entry.name] } });
    } else {
      await walk(root, entry, [...path, entry.name], out);
    }
  }
}

async function fromHandles(handles: (FileHandle | DirHandle)[]): Promise<Picked[]> {
  const out: Picked[] = [];
  for (const h of handles) {
    if (h.kind === "file") out.push({ file: await h.getFile(), source: { kind: "file", handle: h } });
    else await walk(h, h, [], out);
  }
  return out;
}

const PHOTO_TYPES = [
  {
    description: "Photos",
    accept: {
      "image/*": [".jpg", ".jpeg", ".png", ".webp"],
      "application/octet-stream": [".cr2", ".cr3", ".nef", ".arw", ".dng", ".raf", ".orf", ".rw2"],
    },
  },
];

/** Opens the system file picker with handles kept; null where unsupported or cancelled. */
export async function pickFiles(): Promise<Picked[] | null> {
  const w = picker();
  if (!w?.showOpenFilePicker) return null;
  try {
    return await fromHandles(await w.showOpenFilePicker({ multiple: true, types: PHOTO_TYPES }));
  } catch {
    return []; // cancelled
  }
}

export async function chooseUploadDirectory(): Promise<DirHandle | null> {
  const w = picker();
  if (!w?.showDirectoryPicker) return null;
  try {
    return await w.showDirectoryPicker({ mode: "read" });
  } catch {
    return null;
  }
}

export function readUploadDirectory(root: DirHandle): Promise<Picked[]> {
  return fromHandles([root]);
}

/** Opens the folder picker with its handle kept; null where unsupported. */
export async function pickFolder(): Promise<Picked[] | null> {
  const w = picker();
  if (!w?.showDirectoryPicker) return null;
  try {
    return await fromHandles([await w.showDirectoryPicker({ mode: "read" })]);
  } catch {
    return [];
  }
}

/**
 * Handles for dropped items, where the browser gives them. Must be called synchronously inside the
 * drop event (the DataTransfer empties afterwards); await the result later.
 */
export function dropHandles(data: DataTransfer): Promise<Picked[]> | null {
  const items = Array.from(data.items).filter((i) => i.kind === "file") as ItemWithHandle[];
  if (items.length === 0 || !items.every((i) => typeof i.getAsFileSystemHandle === "function")) return null;
  const pending = items.map((i) => i.getAsFileSystemHandle!());
  return Promise.all(pending).then((hs) =>
    fromHandles(hs.filter((h): h is FileHandle | DirHandle => Boolean(h))),
  );
}

export const withoutSource = (files: Iterable<File>): Picked[] =>
  Array.from(files, (file) => ({ file, source: null }));

/**
 * The file again, from its saved handle. Without `ask`, only when permission is already granted;
 * with `ask` (inside a click), the browser asks. Null when it can't be opened or no longer matches.
 */
export async function reopen(source: Source, expected: string, ask: boolean): Promise<File | null> {
  const owner: HandleWithPermission = source.kind === "file" ? source.handle : source.root;
  try {
    let state = (await owner.queryPermission?.({ mode: "read" })) ?? "granted";
    if (state === "prompt" && ask) state = (await owner.requestPermission?.({ mode: "read" })) ?? "denied";
    if (state !== "granted") return null;
    let file: File;
    if (source.kind === "file") {
      file = await source.handle.getFile();
    } else {
      let dir = source.root;
      for (const name of source.path.slice(0, -1)) dir = await dir.getDirectoryHandle(name);
      file = await (await dir.getFileHandle(source.path[source.path.length - 1])).getFile();
    }
    return fingerprint(file) === expected ? file : null; // edited or replaced since: don't mix bytes
  } catch {
    return null; // moved, deleted, or the drive is gone
  }
}

/** The folder picker's handle itself (to remember the folder); undefined where unsupported, null if cancelled. */
export async function chooseFolder(): Promise<DirHandle | null | undefined> {
  const w = picker();
  if (!w?.showDirectoryPicker) return undefined;
  try {
    return await w.showDirectoryPicker({ mode: "read", id: "studio-slate-share" });
  } catch {
    return null;
  }
}

/** Every photo file inside a folder (and its sub-folders), each with a handle to reopen it later. */
export async function readFolderHandle(root: DirHandle): Promise<Picked[]> {
  return fromHandles([root]);
}

/** Read access to a remembered folder: asks only inside a click (`ask`). */
export async function canRead(handle: DirHandle, ask: boolean): Promise<boolean> {
  try {
    let state = (await handle.queryPermission?.({ mode: "read" })) ?? "granted";
    if (state === "prompt" && ask) state = (await handle.requestPermission?.({ mode: "read" })) ?? "denied";
    return state === "granted";
  } catch {
    return false;
  }
}
