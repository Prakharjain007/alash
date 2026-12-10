import { describe, expect, it } from "vitest";

import {
  advance,
  foundMessage,
  SELFIE_EDGE,
  selfieSize,
  START,
  uploadProblem,
  type CheckState,
} from "@/features/guest/liveness-steps";

const face = (blink: number, yaw: number, size = 0.4) => ({ faces: 1, blink, yaw, size });

function run(frames: ReturnType<typeof face>[], from: CheckState = START) {
  let state = from;
  const actions: string[] = [];
  for (const f of frames) {
    const next = advance(state, f);
    state = next.state;
    if (next.action !== "none") actions.push(next.action);
  }
  return { state, actions };
}

describe("selfie liveness steps", () => {
  it("captures the front selfie after a steady, centred face", () => {
    const { state, actions } = run(Array.from({ length: 8 }, () => face(0.05, 0.02)));
    expect(actions).toEqual(["capture_front"]);
    expect(state.step).toBe("blink");
  });

  it("needs a closed-then-open blink before asking for the turn", () => {
    const blink = { step: "blink", steady: 0, closed: false } as const;
    expect(run([face(0.1, 0)], blink).state.step).toBe("blink");
    expect(run([face(0.7, 0), face(0.1, 0)], blink).state.step).toBe("turn");
  });

  it("captures the turned selfie and finishes", () => {
    const turn = { step: "turn", steady: 0, closed: false } as const;
    const { state, actions } = run([face(0.05, 0.3), face(0.05, 0.3), face(0.05, 0.3)], turn);
    expect(actions).toEqual(["capture_turn"]);
    expect(state.step).toBe("done");
  });

  it("resets progress when the face is lost or a second face appears", () => {
    const partial = run(Array.from({ length: 5 }, () => face(0.05, 0)));
    expect(partial.state.steady).toBe(5);
    expect(advance(partial.state, { faces: 2, blink: 0, yaw: 0, size: 0.4 }).state.steady).toBe(0);
    expect(advance(partial.state, { faces: 0, blink: 0, yaw: 0, size: 0 }).state.steady).toBe(0);
  });

  it("ignores a face that is too small or looking away", () => {
    expect(run(Array.from({ length: 10 }, () => face(0.05, 0, 0.1))).actions).toEqual([]);
    expect(run(Array.from({ length: 10 }, () => face(0.05, 0.3))).actions).toEqual([]);
  });
});

describe("selfie upload", () => {
  it("keeps the long side at most SELFIE_EDGE and never upscales", () => {
    expect(selfieSize(1280, 720)).toEqual({ width: SELFIE_EDGE, height: 576 });
    expect(selfieSize(720, 1280)).toEqual({ width: 576, height: SELFIE_EDGE });
    expect(selfieSize(640, 480)).toEqual({ width: 640, height: 480 });
    expect(selfieSize(0, 0)).toEqual({ width: 0, height: 0 });
  });

  it("says how many photos were found, in the right number", () => {
    expect(foundMessage(0)).toBe("Search finished.");
    expect(foundMessage(1)).toBe("Found 1 photo of you.");
    expect(foundMessage(12)).toBe("Found 12 photos of you.");
  });

  it("tells a slow connection apart from other failures", () => {
    expect(uploadProblem(new DOMException("t", "TimeoutError"))).toMatch(/took too long/);
    expect(uploadProblem(new TypeError("Failed to fetch"))).toMatch(/Couldn't send your selfie/);
  });
});
