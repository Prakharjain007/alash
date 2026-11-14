import { describe, expect, it, vi } from "vitest";

import { isTransient, UploadHttpError, withRetry } from "@/features/media/retry";
import { ApiError } from "@/lib/api/errors";

const noSleep = () => Promise.resolve();

describe("upload retries", () => {
  it("treats dropped connections, 429 and 5xx as transient, and 4xx answers as final", () => {
    expect(isTransient(new UploadHttpError(0))).toBe(true);
    expect(isTransient(new UploadHttpError(500))).toBe(true);
    expect(isTransient(new ApiError(429, "rate_limited", "Slow down"))).toBe(true);
    expect(isTransient(new ApiError(0, "network_error", "offline"))).toBe(true);
    expect(isTransient(new ApiError(422, "invalid_image", "Not an image"))).toBe(false);
    expect(isTransient(new UploadHttpError(403))).toBe(false);
    expect(isTransient(new Error("JPEG only"))).toBe(false);
  });

  it("retries a transient failure with growing waits, then succeeds", async () => {
    const sleep = vi.fn<(ms: number) => Promise<void>>(() => Promise.resolve());
    const fn = vi
      .fn<() => Promise<string>>()
      .mockRejectedValueOnce(new UploadHttpError(500))
      .mockRejectedValueOnce(new UploadHttpError(0))
      .mockResolvedValue("ok");
    await expect(withRetry(fn, { sleep, baseMs: 100 })).resolves.toBe("ok");
    expect(fn).toHaveBeenCalledTimes(3);
    const [first, second] = sleep.mock.calls.map(([ms]) => ms);
    expect(first).toBeGreaterThanOrEqual(75);
    expect(second).toBeGreaterThan(first);
  });

  it("gives up after the last attempt and never retries a final error", async () => {
    const always = vi.fn(() => Promise.reject(new UploadHttpError(503)));
    await expect(withRetry(always, { sleep: noSleep, attempts: 3 })).rejects.toBeInstanceOf(UploadHttpError);
    expect(always).toHaveBeenCalledTimes(3);

    const invalid = vi.fn(() => Promise.reject(new ApiError(422, "invalid_image", "Not an image")));
    await expect(withRetry(invalid, { sleep: noSleep })).rejects.toBeInstanceOf(ApiError);
    expect(invalid).toHaveBeenCalledTimes(1);
  });
});
