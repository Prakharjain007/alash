/**
 * The studio's upload queue. One per tab, at app level (not inside the photos panel), so uploads
 * carry on while the studio moves around the app or the tab sits in the background.
 *
 * Every original goes straight from this browser to the studio's Google Drive, in a resumable
 * session our API opens (see the API's DriveUploadTicket); our servers never carry the bytes:
 * - the original, its web copies and its MD5 go side by side, tickets are fetched for several files
 *   ahead, and `pace.ts` finds how many files at once this line can take, so the line never waits
 *   for the computer or for our API;
 * - the file goes in 64 MB chunks; after a dropped connection Google keeps what arrived, the
 *   queue waits for the network (without using up retries), asks Google how much it has and
 *   carries on from there;
 * - after a reload, a crash or a shutdown, the session URL is in IndexedDB, so only the rest is
 *   sent; finished files are never uploaded again;
 * - tries that keep failing don't end the upload: the photo steps aside and comes back by itself,
 *   later each time, and a line that keeps cutting out but moves bytes never runs out of tries;
 * - a photo is "done" only once our API has checked it with Google (right folder, size and MD5), and a
 *   file picked again is checked with the API, never skipped on this browser's memory alone;
 * - one tab sends a photo at a time (`lock`), however many tabs are open;
 * - when Google stops taking a file (the Drive filled up, the session expired, the file arrived
 *   damaged), the API opens a fresh session, on the next Drive if this one is full, and the file
 *   is sent again from the start;
 * - the 2048 px and 400 px web copies are made here too and put to signed storage URLs; when that
 *   isn't possible (RAW, HEIC, an old browser) the server makes them from the original in Drive;
 * - the files themselves come back from saved handles (Chrome/Edge) or from picking them again.
 * Nothing uploads while the browser is closed: that's the desktop app's job.
 */

import { ApiError } from "@/lib/api/errors";

import { isTransient, withRetry, type RetryOptions } from "../retry";
import { DriveHttpError, type DriveReply } from "./drive-upload";
import { Pace } from "./pace";
import type { SavedUpload, SignedPut, UploadPersistence } from "./persist";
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
  /** Tries failed for now; it comes back by itself. */
  comingBack: boolean;
  /** Part of the latest lot of photos, for "288 of 300 uploaded". */
  current: boolean;
};

export type { SignedPut };
export type Ticket = {
  photo_id: string;
  drive_upload_url: string;
  chunk_size: number;
  thumb: SignedPut | null;
  display: SignedPut | null;
};
/** The file is already in this folder (same name and size): nothing to send. */
export const ALREADY_THERE = "already_there";
export type RestartReason = "full" | "gone" | "corrupt" | "busy";
export type Completion = {
  drive_file_id: string;
  md5: string | null;
  width: number | null;
  height: number | null;
  has_copies: boolean;
};
export type Copies = { thumb: Blob; display: Blob; width: number; height: number };

/** The outside world, injected so the queue can be tested without a browser, Google or a server. */
export type UploadDeps = {
  /** One answer per file, in order: its ticket, already there, or why it was refused. */
  tickets(
    folderId: string,
    files: { name: string; size: number; type: string }[],
  ): Promise<(Ticket | typeof ALREADY_THERE | { refused: string })[]>;
  restart(photoId: string, reason: RestartReason, upload: SavedUpload): Promise<Ticket>;
  complete(photoId: string, done: Completion, upload: SavedUpload): Promise<void>;
  abort(photoId: string, upload: SavedUpload): Promise<void>;
  sendChunk(
    url: string,
    file: Blob,
    start: number,
    chunk: number,
    onProgress: (loaded: number) => void,
  ): Promise<DriveReply>;
  askDrive(url: string, size: number): Promise<DriveReply>;
  /** The web copies, or null when this browser can't make them (the server will). */
  makeCopies(file: File): Promise<Copies | null>;
  putCopy(to: SignedPut, body: Blob): Promise<void>;
  /** The file's MD5, or null to skip the check. */
  md5(file: File): Promise<string | null>;
  /** Resolves true if the API answered (any status), false if the network is down. */
  probe(): Promise<boolean>;
  persistence: UploadPersistence;
  /** Holds this upload for this tab: a function to let go, or null while another tab has it. */
  lock?(id: string): Promise<(() => void) | null>;
  /** How long a photo steps aside after its `round`th run of failed tries, or null to give up. */
  comeBackMs?(round: number): number | null;
  /** How many originals at once (shared by every upload in the tab). */
  pace?: Pace;
  retry?: Omit<RetryOptions, "waitForNetwork">;
  probeEveryMs?: number;
};

// Files past the pace's limit that already have their ticket and web copies under way, so a free
// place on the line is filled at once.
const READY_AHEAD = 2;
// Files whose bytes are all sent but still waiting for their copies or our API's check. Bounded, so
// a slow computer or API holds uploads back instead of piling up work.
const FINISHING_AT_ONCE = 8;
const TICKETS_AT_ONCE = 10;
const MAX_RESTARTS = 3;
const OTHER_TAB_MS = 15_000;
const COME_BACK_S = [15, 30, 60, 120, 300];
const COME_BACK_ROUNDS = 30; // about four and a half hours of a service being down
const comeBackMs = (round: number): number | null =>
  round > COME_BACK_ROUNDS ? null : (COME_BACK_S[round - 1] ?? 600) * 1000;
const KEEP_FINISHED_MS = 7 * 24 * 3600 * 1000; // so re-picking a folder skips what's done

type Rec = {
  saved: SavedUpload;
  file: File | null;
  state: UploadState;
  inflight: number;
  /** The saved session may be behind Google (a reload, a broken chunk): ask before sending. */
  unsure: boolean;
  /** A ticket request that includes this file is on its way. */
  asking: Promise<void> | null;
  /** The API said this file is already in the folder. */
  alreadyThere: boolean;
  /** Runs of tries that failed since bytes last got through, and when to start the next one. */
  rounds: number;
  comeBackAt: number;
  /** Waiting to hear that no other tab has it: its ticket can already be asked for with others'. */
  starting: boolean;
  /** The lot of photos it was added with. */
  lot: number;
};

const newRec = (saved: SavedUpload, file: File | null, state: UploadState, unsure: boolean): Rec => ({
  saved,
  file,
  state,
  inflight: 0,
  unsure,
  asking: null,
  alreadyThere: false,
  rounds: 0,
  comeBackAt: 0,
  starting: false,
  lot: 0,
});

/** The file went missing (picked again elsewhere) or the server forgot the upload: start afresh. */
class Restart extends Error {}

/** Why Google or the API stopped taking this file, if a fresh session would fix it. */
function restartReason(e: unknown): RestartReason | null {
  if (e instanceof DriveHttpError) {
    if (e.driveFull) return "full";
    if (e.dailyLimit) return "busy";
    if (e.sessionGone) return "gone";
    return null;
  }
  if (e instanceof ApiError) {
    if (e.code === "upload_corrupt") return "corrupt";
    if (e.code === "upload_incomplete") return "gone"; // Google finished, but not with this file
  }
  return null;
}

export class UploadManager {
  private recs = new Map<string, Rec>();
  private listeners = new Set<() => void>();
  private snapshot: UploadView[] = [];
  private online = true;
  private netWaiters: (() => void)[] = [];
  private probing: ReturnType<typeof setInterval> | null = null;
  private readonly pace: Pace;
  private sending = 0; // files whose original isn't fully sent yet
  private finishing = 0;
  private lot = 1;
  private owner: string | null = null;
  private emitTimer: ReturnType<typeof setTimeout> | null = null;

  constructor(private readonly deps: UploadDeps) {
    this.pace = deps.pace ?? new Pace();
    this.pace.onChange(() => this.pump());
  }

  // --- subscription (React reads it with useSyncExternalStore) -------------------------------

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  getSnapshot = (): UploadView[] => this.snapshot;

  get isOnline(): boolean {
    return this.online;
  }

  /** Bytes per second this tab is uploading at, or 0 while there isn't enough to go by. */
  get speed(): number {
    return this.pace.speed;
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
    const loaded = s.finished ? s.size : (s.sent ?? 0) + r.inflight;
    return {
      id: s.id,
      folderId: s.folderId,
      orderId: s.orderId,
      name: s.name,
      size: s.size,
      loaded: Math.min(s.size, loaded),
      state: r.state,
      error: s.error,
      canReopen: Boolean(s.source),
      comingBack: r.state === "queued" && r.comeBackAt > Date.now(),
      current: r.lot === this.lot,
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
      if (!s.finished && s.photoId && !s.sessionUrl) s.photoId = undefined; // an old storage upload
      this.recs.set(s.id, newRec(s, null, s.finished ? "done" : "needs_file", true));
    }
    this.emit(true);
    await this.reopenAll(false);
    await this.finishArrived();
  }

  /**
   * The tab closed after a photo's last byte but before our API checked it: Google has the whole file,
   * so it's finished without asking the studio for the file again.
   */
  private async finishArrived(): Promise<void> {
    for (const r of [...this.recs.values()]) {
      const s = r.saved;
      if (r.state !== "needs_file" || !s.photoId || !s.sessionUrl) continue;
      if (s.md5 === undefined) continue; // not read to its end here: its file is needed for the check
      const release = await this.hold(r);
      if (!release) continue;
      try {
        const where = await this.deps.askDrive(s.sessionUrl, s.size);
        if (r.state !== "needs_file") continue; // its file was picked meanwhile: the queue has it
        if (!where.done) {
          s.sent = where.received;
          this.emit();
          continue;
        }
        this.set(r, "uploading");
        await this.confirm(r, where.fileId);
        await this.finish(r);
      } catch {
        // still offline, or the file has to be sent again: it waits for its file as before
        if ((r.state as UploadState) === "uploading") this.set(r, "needs_file");
      } finally {
        release();
      }
    }
  }

  private hold(r: Rec): Promise<(() => void) | null> {
    return this.deps.lock?.(r.saved.id) ?? Promise.resolve(() => undefined);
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
   * Queues picked files for a folder. One waiting for its file after a reload picks up where it
   * stopped. One uploaded here before is checked with the API, which knows if it's still there: it's
   * sent again only when it isn't.
   */
  add(folderId: string, orderId: string, picked: Picked[]): { queued: number; alreadyDone: number } {
    if (!this.busy) this.lot++;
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
        if (known.state === "done") {
          alreadyDone++;
          this.forgetSession(known);
          known.saved.finished = false;
          this.attach(known, file, source);
        } else if (known.state === "needs_file" || known.state === "failed") {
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
        finished: false,
        source,
        updatedAt: Date.now(),
      };
      const rec = newRec(saved, file, "queued", false);
      rec.lot = this.lot;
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
    r.lot = this.lot;
    r.rounds = r.comeBackAt = 0;
    if (source) r.saved.source = source;
    this.set(r, "queued");
    void this.save(r);
  }

  /** Retry every failed upload in a folder (or all). */
  retryFailed(folderId?: string): void {
    for (const r of this.recs.values()) {
      if (r.state === "failed" && r.file && (!folderId || r.saved.folderId === folderId)) {
        r.unsure = true;
        r.rounds = r.comeBackAt = 0;
        this.set(r, "queued");
      }
    }
    this.pump();
  }

  /**
   * Discards uploads waiting for their files: forgotten here and on the server (best effort: the
   * server also cleans up after the resume window, and Google drops unused sessions by itself).
   */
  async forgetWaiting(): Promise<void> {
    const gone = [...this.recs.values()].filter((r) => r.state === "needs_file");
    for (const r of gone) this.recs.delete(r.saved.id);
    this.emit(true);
    for (const { saved } of gone) {
      await this.deps.persistence.remove(saved.id);
      if (saved.photoId) await this.deps.abort(saved.photoId, saved).catch(() => undefined);
    }
  }

  /** The studio has read "all uploaded": the next photos count from nought. */
  dismissFinished(): void {
    if (!this.busy) this.lot++;
    this.emit(true);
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
      for (const r of this.recs.values()) r.comeBackAt = 0; // no reason to wait any longer
      this.emit(true);
      this.pump();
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

  private retry<T>(r: Rec, fn: () => Promise<T>, progressed?: () => boolean): Promise<T> {
    const waitForNetwork = this.waitForNetwork(r);
    return withRetry(fn, { attempts: 6, ...this.deps.retry, waitForNetwork, progressed });
  }

  /** Puts the photo back in the queue for later; the others carry on meanwhile. */
  private stepAside(r: Rec, ms: number): void {
    r.comeBackAt = Date.now() + ms;
    r.inflight = 0;
    r.unsure = true;
    this.set(r, "queued", r.saved.error);
    setTimeout(() => {
      this.emit();
      this.pump();
    }, ms + 1);
  }

  // --- the work --------------------------------------------------------------------------------

  private pump(): void {
    for (const r of this.recs.values()) {
      if (this.sending >= this.pace.limit + READY_AHEAD || this.finishing >= FINISHING_AT_ONCE) break;
      if (r.state !== "queued" || !r.file || r.comeBackAt > Date.now()) continue;
      this.sending++;
      this.set(r, "uploading");
      let sent = false;
      const allSent = () => {
        if (sent) return;
        sent = true; // its place on the line goes to the next file while this one is checked
        this.sending--;
        this.finishing++;
        this.pump();
      };
      void this.run(r, allSent).finally(() => {
        if (sent) this.finishing--;
        else this.sending--;
        this.pump();
      });
    }
  }

  private async run(r: Rec, allSent: () => void): Promise<void> {
    r.starting = true;
    const release = await this.hold(r).catch(() => () => undefined);
    if (!release) {
      r.starting = false;
      return this.stepAside(r, OTHER_TAB_MS); // another tab is sending this photo
    }
    try {
      const latest = await this.deps.persistence.get(r.saved.id);
      if (latest && latest.updatedAt > r.saved.updatedAt) {
        // another tab got further with it
        Object.assign(r.saved, latest, { source: r.saved.source ?? latest.source });
        r.unsure = true;
      }
      r.starting = false;
      if (r.saved.finished) this.set(r, "done");
      else await this.work(r, allSent);
    } finally {
      r.starting = false;
      release();
    }
  }

  private forgetSession(r: Rec): void {
    Object.assign(r.saved, { photoId: undefined, sessionUrl: undefined, sent: undefined });
    Object.assign(r.saved, { thumb: undefined, display: undefined, copiesDone: false });
    r.inflight = 0;
  }

  private async finish(r: Rec): Promise<void> {
    r.saved.finished = true;
    r.inflight = 0;
    this.set(r, "done");
    await this.save(r);
  }

  private async work(r: Rec, allSent: () => void): Promise<void> {
    for (let fresh = 0; ; fresh++) {
      try {
        await this.upload(r, allSent);
        return await this.finish(r);
      } catch (e) {
        const forgotten = e instanceof ApiError && (e.status === 404 || e.code === "upload_expired");
        if ((e instanceof Restart || forgotten) && fresh < 2) {
          // the server no longer has this upload (cleaned up after the resume window): start afresh
          this.forgetSession(r);
          continue;
        }
        // a restart after the photo had already arrived
        if (e instanceof ApiError && e.code === "upload_done") return await this.finish(r);
        const message = e instanceof Error ? e.message : "Upload failed";
        const later = isTransient(e) ? (this.deps.comeBackMs ?? comeBackMs)(++r.rounds) : null;
        if (later !== null) {
          r.saved.error = message;
          return this.stepAside(r, later);
        }
        this.set(r, "failed", message);
        await this.save(r);
        return;
      }
    }
  }

  private adopt(r: Rec, t: Ticket): void {
    Object.assign(r.saved, {
      photoId: t.photo_id,
      sessionUrl: t.drive_upload_url,
      chunkSize: t.chunk_size,
      sent: 0,
      thumb: t.thumb,
      display: t.display,
    });
    r.unsure = false;
    r.inflight = 0;
  }

  /** Files to ask tickets for together with `r`: the next ones queued for the same folder. */
  private batchWith(r: Rec): Rec[] {
    const batch = [r];
    const names = new Set([r.saved.name]);
    const most = Math.min(TICKETS_AT_ONCE, this.pace.limit * 2); // a slow line needs fewer ahead
    for (const other of this.recs.values()) {
      if (batch.length >= most) break;
      const s = other.saved;
      if (
        other === r ||
        (other.state !== "queued" && !other.starting) ||
        !other.file ||
        other.asking ||
        other.alreadyThere
      )
        continue;
      if (other.comeBackAt > Date.now()) continue;
      if (s.folderId !== r.saved.folderId || s.photoId || names.has(s.name)) continue;
      names.add(s.name);
      batch.push(other);
    }
    return batch;
  }

  /** Asks for the batch's tickets and saves each one, so a reload uses the same uploads. Returns why
   * the first file was refused, if it was. */
  private async ask(batch: Rec[]): Promise<string | null> {
    const asking = (async () => {
      const answers = await this.deps.tickets(
        batch[0]!.saved.folderId,
        batch.map((r) => r.saved),
      );
      let refused: string | null = null;
      for (const [i, r] of batch.entries()) {
        const answer = answers[i];
        if (answer === ALREADY_THERE) r.alreadyThere = true;
        else if (answer && "photo_id" in answer) {
          this.adopt(r, answer);
          await this.save(r);
        } else if (i === 0) refused = answer?.refused ?? "This file can't be uploaded.";
        // another file refused here asks again by itself when its turn comes
      }
      return refused;
    })();
    const settled = asking.then(
      () => undefined,
      () => undefined,
    );
    for (const r of batch) r.asking = settled;
    try {
      return await asking;
    } finally {
      for (const r of batch) r.asking = null;
    }
  }

  /** Makes sure the file has its Drive session. False when it's already in the folder. */
  private async ticket(r: Rec): Promise<boolean> {
    const s = r.saved;
    if (r.asking) await r.asking; // another file's request includes this one
    if (!r.alreadyThere && !(s.photoId && s.sessionUrl)) {
      const refused = await this.retry(r, async () => {
        const batch = this.batchWith(r);
        const no = await this.ask(batch);
        // alone, the API answers with the exact problem (Drive full, not connected…), not a line of text
        return no && batch.length > 1 ? this.ask([r]) : no;
      });
      if (refused) throw new Error(refused); // wrong type, too large…
    }
    const already = r.alreadyThere;
    r.alreadyThere = false;
    return !already;
  }

  private async upload(r: Rec, allSent: () => void): Promise<void> {
    const s = r.saved;
    const file = r.file;
    if (!file) throw new Restart();
    if (!(await this.ticket(r))) return; // already in this folder: never sent twice
    // side by side: the line carries the original while this computer makes the copies and the MD5
    let copies = this.sendCopies(r, file);
    const hashed = this.hash(r, file);
    for (let restarts = 0; ; restarts++) {
      try {
        const fileId = await this.sendOriginal(r, file);
        allSent();
        await Promise.all([copies, hashed]);
        return await this.confirm(r, fileId);
      } catch (e) {
        const reason = restartReason(e);
        if (!reason || restarts >= MAX_RESTARTS) throw e;
        const t = await this.retry(r, () => this.deps.restart(s.photoId!, reason, s));
        await copies;
        this.adopt(r, t);
        copies = this.sendCopies(r, file); // fresh signed URLs, if the first copies didn't make it
        await this.save(r);
        this.emit(true);
      }
    }
  }

  /** Our API checks with Google that the photo is in its folder and whole. */
  private confirm(r: Rec, fileId: string): Promise<void> {
    const s = r.saved;
    return this.retry(r, () =>
      this.deps.complete(
        s.photoId!,
        {
          drive_file_id: fileId,
          md5: s.md5 || null,
          width: s.copiesDone ? (s.width ?? null) : null,
          height: s.copiesDone ? (s.height ?? null) : null,
          has_copies: Boolean(s.copiesDone),
        },
        s,
      ),
    );
  }

  /** The original's MD5, kept with the progress so a reload doesn't read the file again. */
  private async hash(r: Rec, file: File): Promise<void> {
    if (r.saved.md5 !== undefined) return;
    r.saved.md5 = (await this.deps.md5(file).catch(() => null)) ?? "";
    await this.save(r);
  }

  /** The web copies, when this browser can make them. A failure here never fails the upload. */
  private async sendCopies(r: Rec, file: File): Promise<void> {
    const s = r.saved;
    const { photoId, thumb, display } = s;
    if (s.copiesDone || !thumb || !display) return;
    try {
      const copies = await this.deps.makeCopies(file);
      if (!copies) return;
      await Promise.all([
        this.retry(r, () => this.deps.putCopy(thumb, copies.thumb)),
        this.retry(r, () => this.deps.putCopy(display, copies.display)),
      ]);
      if (s.photoId !== photoId) return; // the upload started afresh meanwhile
      Object.assign(s, { copiesDone: true, width: copies.width, height: copies.height });
      await this.save(r);
    } catch {
      // the server makes them from the original in Drive instead
    }
  }

  /** Sends the original to Google, chunk by chunk, from wherever Google says it stands. */
  private async sendOriginal(r: Rec, file: File): Promise<string> {
    const s = r.saved;
    const url = s.sessionUrl!;
    const chunk = s.chunkSize!;
    let gotThrough = false; // Google has more of the file than at the last failure
    const progressed = () => {
      const yes = gotThrough;
      gotThrough = false;
      if (yes) r.rounds = 0;
      return yes;
    };
    let onLine = false; // the file keeps its place on the line from chunk to chunk
    const leave = () => {
      if (onLine) this.pace.give();
      onLine = false;
    };
    try {
      for (;;) {
        const reply = await this.retry(
          r,
          async () => {
            if (!onLine) {
              await this.pace.take(!s.sent);
              onLine = true;
            }
            let seen = 0;
            try {
              if (r.unsure) {
                const where = await this.deps.askDrive(url, s.size);
                r.unsure = false;
                if (where.done) return where;
                if (where.received > (s.sent ?? 0)) gotThrough = true;
                s.sent = where.received;
                this.emit();
              }
              return await this.deps.sendChunk(url, file, s.sent ?? 0, chunk, (loaded) => {
                this.pace.moved(loaded - seen);
                seen = loaded;
                r.inflight = loaded;
                this.emit();
              });
            } catch (e) {
              r.unsure = true; // part of the chunk may have arrived: ask before the next try
              r.inflight = 0;
              leave(); // while this file waits to retry, another can use the line
              if (e instanceof DriveHttpError && (e.status === 0 || e.status === 429)) this.pace.trouble();
              throw e;
            }
          },
          progressed,
        );
        r.inflight = 0;
        if ((reply.done ? s.size : reply.received) > (s.sent ?? 0)) r.rounds = 0;
        if (reply.done) {
          s.sent = s.size;
          await this.save(r);
          return reply.fileId;
        }
        s.sent = reply.received;
        await this.save(r);
        this.emit();
      }
    } finally {
      leave();
    }
  }
}
