/**
 * Folders the studio opened for sharing, remembered in this browser (Chrome and Edge keep folder
 * handles), so next time it's one "Allow" click instead of finding the folder again. Only the
 * handle and its name are kept: never a file or its bytes.
 */

import type { DirHandle } from "@/features/media/uploads/sources";

export type RecentFolder = { name: string; handle: DirHandle; openedAt: number };

const DB = "studio-slate-share-folders";
const STORE = "folders";
const KEEP = 6;

function open(): Promise<IDBDatabase | null> {
  return new Promise((resolve) => {
    try {
      const r = indexedDB.open(DB, 1);
      r.onupgradeneeded = () => r.result.createObjectStore(STORE, { keyPath: "name" });
      r.onsuccess = () => resolve(r.result);
      r.onerror = () => resolve(null);
    } catch {
      resolve(null);
    }
  });
}

function done<T>(r: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error);
  });
}

export async function recentFolders(): Promise<RecentFolder[]> {
  const db = await open();
  if (!db) return [];
  try {
    const all = (await done(db.transaction(STORE).objectStore(STORE).getAll())) as RecentFolder[];
    return all.sort((a, b) => b.openedAt - a.openedAt).slice(0, KEEP);
  } catch {
    return [];
  }
}

/** Remembers a folder (by name: opening another folder with the same name replaces it). */
export async function rememberFolder(handle: DirHandle): Promise<void> {
  const db = await open();
  if (!db) return;
  try {
    const store = db.transaction(STORE, "readwrite").objectStore(STORE);
    await done(store.put({ name: handle.name, handle, openedAt: Date.now() }));
    const all = (await done(store.getAll())) as RecentFolder[];
    for (const old of all.sort((a, b) => b.openedAt - a.openedAt).slice(KEEP))
      await done(store.delete(old.name));
  } catch {
    // private windows or blocked storage: just not remembered
  }
}

export async function forgetFolder(name: string): Promise<void> {
  const db = await open();
  if (!db) return;
  try {
    await done(db.transaction(STORE, "readwrite").objectStore(STORE).delete(name));
  } catch {
    // nothing to forget
  }
}
