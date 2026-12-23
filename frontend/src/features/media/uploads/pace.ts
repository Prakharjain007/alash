/**
 * How many originals to send at once, found by measuring this studio's line while it uploads. One
 * instance per tab (`linePace`), shared by booking and share uploads: they use the same line.
 *
 * - Every few seconds the throughput is scored as `bytes per second / 1.02^files`, so an extra file
 *   has to earn its place (the utility used by adaptive-concurrency transfer research). More files
 *   while the score improves; back to the last good number when it doesn't, then hold and try again
 *   about once a minute. Fast fibre ends up near the top, a weak line near the bottom.
 * - A rate limit from Google or a dropped connection halves the number. Files already being sent
 *   are never cancelled for it.
 * - New files start at most three a second: Drive accounts start refusing somewhere above that.
 */

export type PaceOptions = {
  now?: () => number;
  start?: number;
  min?: number;
  max?: number;
  /** New files per second (a small burst is allowed). */
  filesPerSecond?: number;
  settleMs?: number;
  windowMs?: number;
  holdMs?: number;
};

const EXTRA_FILE_COST = 1.02;
const BURST = 4; // hidden tabs wake about once a second, so a second's worth must fit in one go
const SPEED_MS = 15_000;
const TROUBLE_EVERY_MS = 5_000; // one dropped line fails every file at once: count it once

type Waiter = { fresh: boolean; go: () => void };

export class Pace {
  private readonly now: () => number;
  private readonly min: number;
  private readonly max: number;
  private readonly perSecond: number;
  private readonly settleMs: number;
  private readonly windowMs: number;
  private readonly holdMs: number;

  private current: number;
  private used = 0;
  private waiting: Waiter[] = [];
  private changed = new Set<() => void>();

  private tokens = BURST;
  private tokensAt: number;
  private wake: ReturnType<typeof setTimeout> | null = null;

  // the running measurement
  private from: number;
  private bytes = 0;
  private samples = 0;
  private fullSamples = 0;
  private last: { limit: number; score: number } | null = null;
  private direction: 1 | -1 = 1;
  private holdUntil = 0;
  private troubleAt = -Infinity;

  private recent: { at: number; bytes: number }[] = [];

  constructor(options: PaceOptions = {}) {
    this.now = options.now ?? (() => performance.now());
    this.min = options.min ?? 2;
    this.max = options.max ?? 12;
    this.current = options.start ?? 3;
    this.perSecond = options.filesPerSecond ?? 3;
    this.settleMs = options.settleMs ?? 2_000;
    this.windowMs = options.windowMs ?? 5_000;
    this.holdMs = options.holdMs ?? 60_000;
    this.tokensAt = this.from = this.now();
  }

  /** Files that may send at the same time right now. */
  get limit(): number {
    return this.current;
  }

  /** Bytes per second over the last seconds, or 0 when there isn't enough to go by yet. */
  get speed(): number {
    const now = this.now();
    const seen = this.recent.filter((r) => now - r.at <= SPEED_MS);
    const first = seen[0];
    if (!first || now - first.at < 3_000) return 0;
    return (seen.reduce((sum, r) => sum + r.bytes, 0) * 1000) / (now - first.at);
  }

  onChange(listener: () => void): () => void {
    this.changed.add(listener);
    return () => this.changed.delete(listener);
  }

  /** Waits for a place on the line. `fresh`: a file's first bytes, which also count to files/second. */
  take(fresh: boolean): Promise<void> {
    return new Promise((go) => {
      const waiter = { fresh, go };
      // a file already partly sent goes first: finish what was started
      if (fresh) this.waiting.push(waiter);
      else this.waiting.unshift(waiter);
      this.admit();
    });
  }

  give(): void {
    this.used--;
    this.admit();
  }

  private admit(): void {
    const now = this.now();
    this.tokens = Math.min(BURST, this.tokens + ((now - this.tokensAt) / 1000) * this.perSecond);
    this.tokensAt = now;
    while (this.waiting.length && this.used < this.current) {
      const next = this.waiting[0]!;
      if (next.fresh && this.tokens < 1) {
        this.wake ??= setTimeout(
          () => {
            this.wake = null;
            this.admit();
          },
          Math.ceil(((1 - this.tokens) / this.perSecond) * 1000) + 1,
        );
        return;
      }
      if (next.fresh) this.tokens--;
      this.waiting.shift();
      this.used++;
      next.go();
    }
  }

  /** Bytes just handed to the line, by any file. */
  moved(bytes: number): void {
    if (bytes <= 0) return;
    const now = this.now();
    const bucket = this.recent[this.recent.length - 1];
    if (bucket && now - bucket.at < 500) bucket.bytes += bytes;
    else {
      this.recent.push({ at: now, bytes });
      while (now - this.recent[0]!.at > SPEED_MS) this.recent.shift();
    }
    if (now - this.from < this.settleMs) return; // the last change is still taking effect
    this.bytes += bytes;
    this.samples++;
    if (this.used >= this.current) this.fullSamples++;
    const elapsed = now - this.from - this.settleMs;
    if (elapsed >= this.windowMs) this.judge(this.bytes / elapsed, now);
  }

  private judge(rate: number, now: number): void {
    const busy = this.fullSamples >= this.samples * 0.8;
    this.measureFrom(now);
    // places stood empty (the last files, or files/second is the limit): says nothing about the line
    if (!busy) {
      this.last = null;
      return;
    }
    const score = rate / EXTRA_FILE_COST ** this.current;
    const before = this.last;
    if (!before) {
      this.last = { limit: this.current, score };
      if (now >= this.holdUntil) this.step(now);
      return;
    }
    if (before.limit === this.current) {
      this.last = { limit: this.current, score };
      if (now >= this.holdUntil) this.step(now);
      return;
    }
    // more files must clearly help; fewer files only have to do as well
    const better = this.direction > 0 ? score > before.score * 1.02 : score >= before.score * 0.99;
    if (better) {
      this.last = { limit: this.current, score };
      this.step(now);
    } else {
      this.direction = this.direction > 0 ? -1 : 1; // the other way next time
      this.holdUntil = now + this.holdMs;
      this.last = null;
      this.change(before.limit);
    }
  }

  private step(now: number): void {
    const by = this.direction > 0 ? Math.max(1, Math.round(this.current / 2)) : -1;
    const next = Math.min(this.max, Math.max(this.min, this.current + by));
    if (next === this.current) {
      this.direction = this.direction > 0 ? -1 : 1;
      this.holdUntil = now + this.holdMs;
    } else this.change(next);
  }

  private measureFrom(now: number): void {
    this.from = now;
    this.bytes = this.samples = this.fullSamples = 0;
  }

  private change(limit: number): void {
    this.current = limit;
    this.admit();
    this.changed.forEach((listener) => listener());
  }

  /** Google asked to slow down, or the connection dropped. */
  trouble(): void {
    const now = this.now();
    if (now - this.troubleAt < TROUBLE_EVERY_MS) return;
    this.troubleAt = now;
    this.last = null;
    this.direction = 1;
    this.holdUntil = now + this.holdMs / 2;
    this.measureFrom(now);
    this.change(Math.max(this.min, Math.floor(this.current / 2)));
  }
}

/** This tab's line. */
export const linePace = new Pace();
