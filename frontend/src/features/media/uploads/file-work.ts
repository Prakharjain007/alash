/**
 * Web copies and MD5 for uploads, in a few Web Workers. Decoding a 24 MP photo takes ~100 MB of
 * memory, so each worker makes one photo's copies at a time, and a computer with little memory gets
 * one. Without workers (or if they fail to load) the page does the work itself.
 */

import { makeWebCopies, WebCopyError, type WebCopies } from "@/features/shares/web-copies";

import type { Job, JobDone } from "./copies.worker";
import { md5OfBlob } from "./md5";

/** The worker itself broke (not the photo): do this job on the page. */
class WorkerGone extends Error {}

type Pending = { resolve: (value: unknown) => void; reject: (error: Error) => void };

class Helper {
  private readonly jobs = new Map<number, Pending>();
  private next = 0;
  private copies: Promise<unknown> = Promise.resolve();
  broken = false;
  /** Jobs given to this worker and not finished. */
  load = 0;

  constructor(private readonly worker: Worker) {
    worker.onmessage = ({ data }: MessageEvent<JobDone>) => {
      const job = this.jobs.get(data.id);
      this.jobs.delete(data.id);
      if (data.error === undefined) job?.resolve(data.value);
      else job?.reject(data.forStudio ? new WebCopyError(data.error) : new Error(data.error));
    };
    worker.onerror = worker.onmessageerror = () => {
      this.broken = true;
      worker.terminate();
      this.jobs.forEach((job) => job.reject(new WorkerGone()));
      this.jobs.clear();
    };
  }

  run(kind: Job["kind"], file: Blob): Promise<unknown> {
    this.load++;
    return this.start(kind, file).finally(() => this.load--);
  }

  private start(kind: Job["kind"], file: Blob): Promise<unknown> {
    const send = () =>
      new Promise<unknown>((resolve, reject) => {
        if (this.broken) return reject(new WorkerGone());
        const id = this.next++;
        this.jobs.set(id, { resolve, reject });
        this.worker.postMessage({ id, kind, file } satisfies Job);
      });
    if (kind === "md5") return send();
    const mine = this.copies.then(send);
    this.copies = mine.catch(() => undefined);
    return mine;
  }
}

const helpers: Partial<Record<Job["kind"], Helper[]>> = {};
let onPage: Promise<unknown> = Promise.resolve();

/** Hidden tabs get a slower share of the processor, so a computer that can has workers to spare. */
function howMany(kind: Job["kind"]): number {
  const memory = (navigator as Navigator & { deviceMemory?: number }).deviceMemory ?? 8;
  const cores = navigator.hardwareConcurrency;
  if (memory <= 4 || cores <= 2) return 1;
  return kind === "copies" && cores >= 8 ? 3 : 2;
}

/** The least busy worker for this kind of job. Hashing has its own, so it never waits for decoding. */
function helper(kind: Job["kind"]): Helper | null {
  if (typeof Worker === "undefined" || typeof OffscreenCanvas === "undefined") return null;
  if (!helpers[kind]) {
    try {
      helpers[kind] = Array.from(
        { length: howMany(kind) },
        () => new Helper(new Worker(new URL("./copies.worker.ts", import.meta.url), { type: "module" })),
      );
    } catch {
      helpers[kind] = [];
    }
  }
  const working = helpers[kind].filter((h) => !h.broken);
  return working.reduce<Helper | null>((best, h) => (best && best.load <= h.load ? best : h), null);
}

async function work<T>(kind: Job["kind"], file: Blob, here: () => Promise<T>): Promise<T> {
  const one = helper(kind);
  if (one) {
    try {
      return (await one.run(kind, file)) as T;
    } catch (e) {
      if (!(e instanceof WorkerGone)) throw e;
    }
  }
  const mine = onPage.then(here); // one at a time: this is the page's own thread
  onPage = mine.catch(() => undefined);
  return mine;
}

export const webCopies = (file: File): Promise<WebCopies> => work("copies", file, () => makeWebCopies(file));
export const md5 = (file: File): Promise<string> => work("md5", file, () => md5OfBlob(file));
