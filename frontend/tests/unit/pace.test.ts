import { describe, expect, it, vi } from "vitest";

import { Pace } from "@/features/media/uploads/pace";
import { progressNote } from "@/features/media/uploads/progress-note";

/**
 * A simulated line: each file can use at most `perFile` MB/s and all of them together at most `line`.
 * Runs the pace against it for `seconds` and returns how many files it settled on over time.
 */
async function drive(line: number, perFile: number, seconds: number, loss = 0) {
  let now = 0;
  const pace = new Pace({ now: () => now, filesPerSecond: 1e9 });
  let sending = 0;
  const add = () => void pace.take(false).then(() => void sending++);
  for (let i = 0; i < 20; i++) add(); // always more files than places
  const limits: number[] = [];
  for (let t = 0; t < seconds * 10; t++) {
    now += 100;
    await Promise.resolve();
    while (sending > pace.limit) {
      sending--; // a file finished and another waits for its place
      pace.give();
      add();
    }
    const crowd = Math.max(0, 1 - loss * sending); // too many files get in each other's way
    pace.moved(Math.min(line, sending * perFile) * crowd * 1e5);
    limits.push(pace.limit);
  }
  return { limits, pace };
}

const average = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;

describe("upload pace", () => {
  it("climbs on a fast line where every extra file helps", async () => {
    const { limits } = await drive(100, 5, 60);
    expect(Math.max(...limits)).toBe(12);
    expect(average(limits.slice(-300))).toBeGreaterThan(9);
  });

  it("stays low on a slow line one or two files already fill", async () => {
    const { limits } = await drive(1, 5, 240, 0.02);
    expect(average(limits.slice(-600))).toBeLessThan(3.5);
  });

  it("halves on trouble, once per drop, and never goes below two", () => {
    let now = 0;
    const pace = new Pace({ now: () => now, start: 12 });
    pace.trouble();
    pace.trouble(); // the other files failing in the same drop
    expect(pace.limit).toBe(6);
    for (let i = 0; i < 5; i++) {
      now += 10_000;
      pace.trouble();
    }
    expect(pace.limit).toBe(2);
  });

  it("starts at most three new files a second, and lets started ones carry on first", async () => {
    vi.useFakeTimers();
    try {
      const pace = new Pace({ now: () => Date.now(), start: 12 });
      let started = 0;
      for (let i = 0; i < 12; i++) void pace.take(true).then(() => started++);
      await vi.advanceTimersByTimeAsync(0);
      expect(started).toBe(4); // the burst
      await vi.advanceTimersByTimeAsync(1010);
      expect(started).toBe(7);
      let resumed = false;
      void pace.take(false).then(() => (resumed = true));
      await vi.advanceTimersByTimeAsync(0);
      expect(resumed).toBe(true); // no waiting for a new file's turn
    } finally {
      vi.useRealTimers();
    }
  });

  it("reports the speed once it has seen a few seconds of it", () => {
    let now = 0;
    const pace = new Pace({ now: () => now });
    pace.moved(1_000_000);
    expect(pace.speed).toBe(0);
    for (let i = 0; i < 10; i++) {
      now += 1000;
      pace.moved(1_000_000);
    }
    expect(pace.speed).toBeCloseTo(1_100_000, -4);
  });
});

describe("upload progress note", () => {
  it("says the speed and the time left", () => {
    expect(progressNote(0, 1e9)).toBe("");
    expect(progressNote(5_250_000, 5_250_000 * 60 * 18)).toBe("42 Mbps, about 18 min left");
    expect(progressNote(1e6 / 8, 1e6)).toBe("1 Mbps, about a minute left");
    expect(progressNote(1e6, 1e6 * 60 * 140)).toBe("8 Mbps, about 2 h 20 min left");
    expect(progressNote(1e6, 1e6 * 60 * 119)).toBe("8 Mbps, about 2 h left");
  });
});
