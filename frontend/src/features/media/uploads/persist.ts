import type { Source } from "./sources";

export type SignedPut = { url: string; headers?: Record<string, string> };

/** What survives a reload: where each upload stands, never the file's bytes. */
export type SavedUpload = {
  id: string;
  owner: string; // "<user id>:<studio id>": another account on this browser never sees these
  folderId: string;
  orderId: string;
  name: string;
  size: number;
  lastModified: number;
  type: string;
  photoId?: string;
  /** Google's resumable session for the original (no token in it), and how much Google has. */
  sessionUrl?: string;
  sent?: number;
  chunkSize?: number;
  /** Signed links for the web copies (they last minutes; after that the server makes the copies). */
  thumb?: SignedPut | null;
  display?: SignedPut | null;
  /** The file's MD5, sent with "complete" so the server can check what Google received. */
  md5?: string;
  /** The browser put both web copies; their size is the upright photo's. */
  copiesDone?: boolean;
  width?: number;
  height?: number;
  finished: boolean;
  error?: string;
  source: Source | null; // a File System Access handle (Chrome/Edge), structured-cloneable
  updatedAt: number;
};

export interface UploadPersistence {
  all(owner: string): Promise<SavedUpload[]>;
  get(id: string): Promise<SavedUpload | undefined>;
  put(item: SavedUpload): Promise<void>;
  remove(id: string): Promise<void>;
}

const STORE = "uploads";

function request<T>(r: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error);
  });
}

/** IndexedDB, per browser profile. Fails soft: private windows or blocked storage just don't resume. */
export class IndexedDbPersistence implements UploadPersistence {
  private db: Promise<IDBDatabase | null> | null = null;

  constructor(private readonly name: string) {}

  private open(): Promise<IDBDatabase | null> {
    this.db ??= new Promise((resolve) => {
      try {
        const r = indexedDB.open(this.name, 1);
        r.onupgradeneeded = () =>
          r.result.createObjectStore(STORE, { keyPath: "id" }).createIndex("owner", "owner");
        r.onsuccess = () => resolve(r.result);
        r.onerror = () => resolve(null);
      } catch {
        resolve(null);
      }
    });
    return this.db;
  }

  async all(owner: string): Promise<SavedUpload[]> {
    const db = await this.open();
    if (!db) return [];
    try {
      const index = db.transaction(STORE).objectStore(STORE).index("owner");
      return (await request(index.getAll(owner))) as SavedUpload[];
    } catch {
      return [];
    }
  }

  async get(id: string): Promise<SavedUpload | undefined> {
    const db = await this.open();
    try {
      return (await request(db!.transaction(STORE).objectStore(STORE).get(id))) as SavedUpload | undefined;
    } catch {
      return undefined;
    }
  }

  async put(item: SavedUpload): Promise<void> {
    const db = await this.open();
    try {
      await request(db!.transaction(STORE, "readwrite").objectStore(STORE).put(item));
    } catch {
      // handles that can't be cloned, quota, blocked storage: this upload just won't resume
      if (item.source) await this.put({ ...item, source: null }).catch(() => undefined);
    }
  }

  async remove(id: string): Promise<void> {
    const db = await this.open();
    try {
      await request(db!.transaction(STORE, "readwrite").objectStore(STORE).delete(id));
    } catch {
      // nothing to do
    }
  }
}

/** For tests and browsers without IndexedDB. */
export class MemoryPersistence implements UploadPersistence {
  readonly items = new Map<string, SavedUpload>();
  async all(owner: string) {
    return [...this.items.values()].filter((i) => i.owner === owner).map((i) => ({ ...i }));
  }
  async get(id: string) {
    const item = this.items.get(id);
    return item && { ...item };
  }
  async put(item: SavedUpload) {
    this.items.set(item.id, { ...item });
  }
  async remove(id: string) {
    this.items.delete(id);
  }
}

/** Where one queue keeps its progress. */
export const savedUploads = (name: string): UploadPersistence =>
  typeof window !== "undefined" && "indexedDB" in window
    ? new IndexedDbPersistence(name)
    : new MemoryPersistence();
