/**
 * The studio's upload queue. One per tab, at app level (not inside the photos panel), so uploads
 * carry on while the studio moves around the app or the tab sits in the background.
 *
 * Every photo uploads in parts (multipart, see the API's UploadTicket):
 * - a dropped connection loses at most the parts in flight; the queue waits for the network
 *   (without using up retries) and carries on;
 * - after a reload, a crash or a shutdown, what's done is in IndexedDB and the server's part list,
 *   so only missing parts are sent; finished files are never uploaded again;
 * - the files themselves come back from saved handles (Chrome/Edge) or from picking them again.
 * Nothing uploads while the browser is closed: that's the desktop app's job (later).
 */

import { ApiError } from "@/lib/api/errors";

import { isExpiredUpload, UploadHttpError, withRetry, type RetryOptions } from "../retry";
import type { SavedUpload, UploadPersistence } from "./persist";
import { fingerprint, reopen, type Picked, type Source } from "./sources";

export type UploadState = "queued" | "uploading" | "offline" | "needs_file" | "done" | "failed";

/** What the UI shows for one file. */
export type UploadView = {
  id: string;
  folderId: string;
  orderId: string;
  name: string;
  size: number;
  loaded: number;
  state: UploadState;
  error?: string;
  canReopen: boolean;
};

export type PartUrl = { part_number: number; url: string };
export type Ticket = {
  photo_id: string;
  upload_token: string;
  part_size: number;
  part_count: number;
  parts: PartUrl[];
};
export type Resume = {
  completed: boolean;
  part_size: number;
  part_count: number;
  done_parts: number[];
  parts: PartUrl[];
};

/** The outside world, injected so the queue can be tested without a browser or a server. */
export type UploadDeps = {
  ticket(folderId: string, file: { name: string; size: number; type: string }): Promise<Ticket | string>;
  resume(photoId: string, token: string): Promise<Resume>;
  complete(photoId: string, token: string): Promise<void>;
  abort(photoId: string, token: string): Promise<void>;
  putPart(url: string, body: Blob, onProgress: (loaded: number) => void): Promise<void>;
  /** Resolves true if the API answered (any status), false if the network is down. */
  probe(): Promise<boolean>;
  persistence: UploadPersistence;
  retry?: Omit<RetryOptions, "waitForNetwork">;
  probeEveryMs?: number;
};

const PARTS_AT_ONCE = 6; // across all files: enough to fill a studio's uplink
// Most wedding JPEGs are one or two 8 MB parts, so as many files as part slots keeps every slot
// busy, and one file's ticket/complete round trips overlap other files' bytes. The part slots
// above still cap the bandwidth used.
const FILES_AT_ONCE = PARTS_AT_ONCE;
const PARTS_PER_FILE = 3;
const KEEP_FINISHED_MS = 7 * 24 * 3600 * 1000; // so re-picking a folder skips what's done

type Rec = {
  saved: SavedUpload;
  file: File | null;
  state: UploadState;
  inflight: Map<number, number>;
};

class Slots {
  private free: number;
  private waiting: (() => void)[] = [];
  constructor(n: number) {
    this.free = n;
  }
  async take(): Promise<void> {
    if (this.free > 0) {
      this.free--;
      return;
    }
    await new Promise<void>((r) => this.waiting.push(r));
  }
  give(): void {
    const next = this.waiting.shift();
    if (next) next();
    else this.free++;
  }
}

class Restart extends Error {}

export class UploadManager {
  private recs = new Map<string, Rec>();
  private listeners = new Set<() => void>();
  private snapshot: UploadView[] = [];
  private online = true;
  private netWaiters: (() => void)[] = [];
  private probing: ReturnType<typeof setInterval> | null = null;
  private slots = new Slots(PARTS_AT_ONCE);
  private running = 0;
  private owner: string | null = null;
  private emitTimer: ReturnType<typeof setTimeout> | null = null;

  constructor(private readonly deps: UploadDeps) {}

  // --- subscription (React reads it with useSyncExternalStore) -------------------------------

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  getSnapshot = (): UploadView[] => this.snapshot;

  get isOnline(): boolean {
    return this.online;
  }

  /** Something is being sent or waiting to be sent in this tab. */
  get busy(): boolean {
    return [...this.recs.values()].some((r) => ["queued", "uploading", "offline"].includes(r.state));
  }

  private emit(now = false): void {
    const flush = () => {
      this.emitTimer = null;
      this.snapshot = [...this.recs.values()]
        .filter((r) => !(r.state === "done" && r.saved.finished && !r.file)) // restored history stays hidden
        .map((r) => this.view(r));
      this.listeners.forEach((l) => l());
    };
    if (now) {
      if (this.emitTimer) clearTimeout(this.emitTimer);
      flush();
    } else {
      this.emitTimer ??= setTimeout(flush, 200); // progress: a few times a second is plenty
    }
  }

  private view(r: Rec): UploadView {
    const s = r.saved;
    const partSize = s.partSize ?? 0;
    const done = s.finished
      ? s.size
      : s.doneParts.reduce((sum, n) => sum + Math.min(partSize, s.size - (n - 1) * partSize), 0);
    let inflight = 0;
    r.inflight.forEach((b) => (inflight += b));
    return {
      id: s.id,
      folderId: s.folderId,
      orderId: s.orderId,
      name: s.name,
      size: s.size,
      loaded: Math.min(s.size, done + inflight),
      state: r.state,
      error: s.error,
      canReopen: Boolean(s.source),
    };
  }

  private set(r: Rec, state: UploadState, error?: string): void {
    r.state = state;
    r.saved.error = error;
    this.emit(true);
  }

  private save(r: Rec): Promise<void> {
    r.saved.updatedAt = Date.now();
    return this.deps.persistence.put(r.saved);
  }

  // --- the session: whose uploads these are ---------------------------------------------------

  /** Loads this account's unfinished uploads. Files reopen by themselves where permission stands. */
  async start(owner: string): Promise<void> {
    if (this.owner === owner) return;
    this.owner = owner;
    for (const [id, r] of this.recs) if (r.saved.owner !== owner && !r.file) this.recs.delete(id);
    const saved = await this.deps.persistence.all(owner);
    for (const s of saved) {
      if (this.recs.has(s.id)) continue;
      if (s.finished && Date.now() - s.updatedAt > KEEP_FINISHED_MS) {
        await this.deps.persistence.remove(s.id);
        continue;
      }
      this.recs.set(s.id, {
        saved: s,
        file: null,
        state: s.finished ? "done" : "needs_file",
        inflight: new Map(),
      });
    }
    this.emit(true);
    await this.reopenAll(false);
  }

  /** Reopens saved files (Chrome/Edge). With `ask` it must run inside a click: the browser asks once. */
  async reopenAll(ask: boolean): Promise<number> {
    let reopened = 0;
    for (const r of this.recs.values()) {
      if (r.state !== "needs_file" || !r.saved.source) continue;
      const file = await reopen(r.saved.source, fingerprint(r.saved), ask);
      if (file) {
        r.file = file;
        this.set(r, "queued");
        reopened++;
      }
    }
    this.pump();
    return reopened;
  }

  // --- adding files -----------------------------------------------------------------------------

  /**
   * Queues picked files for a folder. A file already uploaded there (same name, size and date) is
   * skipped; one waiting for its file after a reload picks up where it stopped.
   */
  add(folderId: string, orderId: string, picked: Picked[]): { queued: number; alreadyDone: number } {
    if (!this.owner) throw new Error("UploadManager.start() first");
    let queued = 0;
    let alreadyDone = 0;
    const existing = new Map<string, Rec>();
    for (const r of this.recs.values()) {
      if (r.saved.folderId === folderId) existing.set(fingerprint(r.saved), r);
    }
    for (const { file, source } of picked) {
      const known = existing.get(fingerprint(file));
      if (known) {
        if (known.state === "done") alreadyDone++;
        else if (known.state === "needs_file" || known.state === "failed") {
          this.attach(known, file, source);
          queued++;
        }
        continue;
      }
      const saved: SavedUpload = {
        id: crypto.randomUUID(),
        owner: this.owner,
        folderId,
        orderId,
        name: file.name,
        size: file.size,
        lastModified: file.lastModified,
        type: file.type || "application/octet-stream",
        doneParts: [],
        finished: false,
        source,
        updatedAt: Date.now(),
      };
      const rec: Rec = { saved, file, state: "queued", inflight: new Map() };
      this.recs.set(saved.id, rec);
      existing.set(fingerprint(file), rec);
      void this.save(rec);
      queued++;
    }
    this.emit(true);
    this.pump();
    return { queued, alreadyDone };
  }

  /** Files chosen again after a reload (any folder): matched to waiting uploads by fingerprint. */
  supply(picked: Picked[]): number {
    const waiting = new Map<string, Rec>();
    for (const r of this.recs.values()) if (r.state === "needs_file") waiting.set(fingerprint(r.saved), r);
    let matched = 0;
    for (const { file, source } of picked) {
      const r = waiting.get(fingerprint(file));
      if (!r) continue;
      waiting.delete(fingerprint(file));
      this.attach(r, file, source);
      matched++;
    }
    this.pump();
    return matched;
  }

  private attach(r: Rec, file: File, source: Source | null): void {
    r.file = file;
    if (source) r.saved.source = source;
    this.set(r, "queued");
    void this.save(r);
  }

  /** Retry every failed upload in a folder (or all). */
  retryFailed(folderId?: string): void {
    for (const r of this.recs.values()) {
      if (r.state === "failed" && r.file && (!folderId || r.saved.folderId === folderId))
        this.set(r, "queued");
    }
    this.pump();
  }

  /**
   * Discards uploads waiting for their files: forgotten here, and the parts already sent are
   * removed on the server (best effort: the server also cleans up after the resume window).
   */
  async forgetWaiting(): Promise<void> {
    const gone = [...this.recs.values()].filter((r) => r.state === "needs_file");
    for (const r of gone) this.recs.delete(r.saved.id);
    this.emit(true);
    for (const { saved } of gone) {
      await this.deps.persistence.remove(saved.id);
      if (saved.photoId && saved.token)
        await this.deps.abort(saved.photoId, saved.token).catch(() => undefined);
    }
  }

  /** Clears finished and failed rows from a folder's list (history is kept for duplicate checks). */
  clearFinished(folderId: string): void {
    for (const [id, r] of this.recs) {
      if (r.saved.folderId !== folderId) continue;
      if (r.state === "done") r.file = null; // hidden, still remembered for "already uploaded"
      if (r.state === "failed") {
        this.recs.delete(id);
        void this.deps.persistence.remove(id);
      }
    }
    this.emit(true);
  }

  // --- network ---------------------------------------------------------------------------------

  /** The browser says it's back online (or offline). Called from window events. */
  setOnline(online: boolean): void {
    if (online) void this.checkNetwork();
    else this.goOffline();
  }

  private goOffline(): void {
    if (!this.online) return;
    this.online = false;
    this.emit(true);
    this.probing ??= setInterval(() => void this.checkNetwork(), this.deps.probeEveryMs ?? 10_000);
  }

  private async checkNetwork(): Promise<boolean> {
    const up = await this.deps.probe();
    if (!up) {
      this.goOffline();
      return false;
    }
    if (this.probing) clearInterval(this.probing);
    this.probing = null;
    if (!this.online) {
      this.online = true;
      this.netWaiters.splice(0).forEach((resolve) => resolve());
      this.emit(true);
    }
    return true;
  }

  /** For withRetry: if the network is down, waits until it's back and says so (true). */
  private waitForNetwork(r: Rec): () => Promise<boolean> {
    return async () => {
      if (this.online && (await this.checkNetwork())) return false; // up: a real failure, count it
      this.set(r, "offline");
      await new Promise<void>((resolve) => this.netWaiters.push(resolve));
      this.set(r, "uploading");
      return true;
    };
  }

  private retry<T>(r: Rec, fn: () => Promise<T>): Promise<T> {
    return withRetry(fn, { attempts: 6, ...this.deps.retry, waitForNetwork: this.waitForNetwork(r) });
  }

  // --- the work --------------------------------------------------------------------------------

  private pump(): void {
    for (const r of this.recs.values()) {
      if (this.running >= FILES_AT_ONCE) break;
      if (r.state !== "queued" || !r.file) continue;
      this.running++;
      this.set(r, "uploading");
      void this.run(r).finally(() => {
        this.running--;
        this.pump();
      });
    }
  }

  private async run(r: Rec): Promise<void> {
    for (let restarts = 0; ; restarts++) {
      try {
        await this.upload(r);
        r.saved.finished = true;
        r.saved.doneParts = [];
        r.inflight.clear();
        this.set(r, "done");
        await this.save(r);
        return;
      } catch (e) {
        if ((e instanceof Restart || isExpiredUpload(e)) && restarts < 2) {
          // the server no longer has this upload (expired or cleaned up): start the file afresh
          Object.assign(r.saved, { photoId: undefined, token: undefined, doneParts: [] });
          r.inflight.clear();
          continue;
        }
        const message = e instanceof Error ? e.message : "Upload failed";
        this.set(r, "failed", message);
        await this.save(r);
        return;
      }
    }
  }

  private async upload(r: Rec): Promise<void> {
    const s = r.saved;
    let urls: Map<number, string>;
    if (!s.photoId || !s.token) {
      const t = await this.retry(r, () => this.deps.ticket(s.folderId, s));
      if (typeof t === "string") throw new Error(t); // refused: wrong type, too large…
      Object.assign(s, {
        photoId: t.photo_id,
        token: t.upload_token,
        partSize: t.part_size,
        partCount: t.part_count,
        doneParts: [],
      });
      await this.save(r);
      urls = new Map(t.parts.map((p) => [p.part_number, p.url]));
    } else {
      const next = await this.resume(r);
      if (next === "completed") return;
      urls = next;
    }
    for (let round = 0; ; round++) {
      await this.sendParts(r, urls);
      try {
        await this.retry(r, () => this.deps.complete(s.photoId!, s.token!));
        return;
      } catch (e) {
        if (!(e instanceof ApiError && e.code === "upload_incomplete") || round >= 2) throw e;
        const next = await this.resume(r); // storage is missing a part we thought was sent
        if (next === "completed") return;
        urls = next;
      }
    }
  }

  /** The server's view: which parts storage holds (it's the truth), fresh URLs for the rest. */
  private async resume(r: Rec): Promise<Map<number, string> | "completed"> {
    const s = r.saved;
    const out = await this.retry(r, () => this.deps.resume(s.photoId!, s.token!));
    if (out.completed) return "completed";
    s.partSize = out.part_size;
    s.partCount = out.part_count;
    s.doneParts = out.done_parts;
    r.inflight.clear();
    await this.save(r);
    this.emit(true);
    return new Map(out.parts.map((p) => [p.part_number, p.url]));
  }

  private async sendParts(r: Rec, urls: Map<number, string>): Promise<void> {
    const s = r.saved;
    const todo: number[] = [];
    for (let n = 1; n <= s.partCount!; n++) if (!s.doneParts.includes(n)) todo.push(n);
    const lanes = Array.from({ length: Math.min(PARTS_PER_FILE, todo.length) }, async () => {
      for (let n = todo.shift(); n !== undefined; n = todo.shift()) await this.sendPart(r, n, urls);
    });
    const results = await Promise.allSettled(lanes);
    const failed = results.find((x): x is PromiseRejectedResult => x.status === "rejected");
    if (failed) throw failed.reason;
  }

  private async sendPart(r: Rec, n: number, urls: Map<number, string>): Promise<void> {
    const s = r.saved;
    const file = r.file;
    if (!file) throw new Restart();
    const start = (n - 1) * s.partSize!;
    const body = file.slice(start, Math.min(s.size, start + s.partSize!));
    await this.slots.take();
    try {
      for (let refreshed = false; ; refreshed = true) {
        const url = urls.get(n);
        if (!url) return; // the server already has it
        try {
          await this.retry(r, () =>
            this.deps.putPart(url, body, (loaded) => {
              r.inflight.set(n, loaded);
              this.emit();
            }),
          );
          break;
        } catch (e) {
          // signed URLs last minutes; a long pause (offline, asleep) outlives them
          if (refreshed || !(e instanceof UploadHttpError && e.status === 403)) throw e;
          const next = await this.resume(r);
          if (next === "completed") return;
          next.forEach((u, k) => urls.set(k, u));
          if (s.doneParts.includes(n)) return;
        }
      }
      r.inflight.delete(n);
      if (!s.doneParts.includes(n)) s.doneParts = [...s.doneParts, n];
      this.emit();
      await this.save(r);
    } finally {
      this.slots.give();
    }
  }
}
