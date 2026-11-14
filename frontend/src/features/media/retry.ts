import { ApiError } from "@/lib/api/errors";

/** A failed PUT to a signed upload URL (0 = the network dropped). */
export class UploadHttpError extends Error {
  constructor(readonly status: number) {
    super(status === 0 ? "Network error while uploading." : `Upload failed (HTTP ${status}).`);
    this.name = "UploadHttpError";
  }
}

/** Worth trying again: dropped connections, rate limits and server-side hiccups, never a 4xx answer. */
export function isTransient(error: unknown): boolean {
  const status = error instanceof ApiError || error instanceof UploadHttpError ? error.status : undefined;
  if (status === undefined) return false;
  return status === 0 || status === 408 || status === 429 || status >= 500;
}

/** An upload answer that ends this attempt at the file: the upload must start again from a new ticket. */
export function isExpiredUpload(error: unknown): boolean {
  if (error instanceof ApiError) return error.code === "upload_expired";
  return error instanceof UploadHttpError && error.status === 409;
}

export type RetryOptions = {
  attempts?: number;
  baseMs?: number;
  sleep?: (ms: number) => Promise<void>;
  /**
   * Called on a transient failure before it counts as an attempt. Resolves `true` when it had to wait
   * for the connection to come back: that failure was the network's fault and isn't counted.
   */
  waitForNetwork?: () => Promise<boolean>;
};

const wait = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

/**
 * Runs `fn`, retrying transient failures with exponential backoff and jitter (1 s, 2 s, 4 s…).
 * While the browser is offline, failures wait for the connection instead of using up attempts.
 */
export async function withRetry<T>(
  fn: () => Promise<T>,
  { attempts = 4, baseMs = 1000, sleep = wait, waitForNetwork }: RetryOptions = {},
): Promise<T> {
  for (let attempt = 1; ;) {
    try {
      return await fn();
    } catch (error) {
      if (!isTransient(error)) throw error;
      if (waitForNetwork && (await waitForNetwork())) continue; // offline: not this attempt's fault
      if (attempt >= attempts) throw error;
      await sleep(baseMs * 2 ** (attempt - 1) * (0.75 + Math.random() * 0.5));
      attempt++;
    }
  }
}
