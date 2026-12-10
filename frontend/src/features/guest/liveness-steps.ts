import type { FrameReading } from "./liveness";

/**
 * The selfie check as a small state machine, kept pure so it is unit tested.
 * look (face centred, steady) → capture front → blink (closed then open) → turn (slight head turn) → capture turn.
 */
export type Step = "look" | "blink" | "turn" | "done";
export type CheckState = { step: Step; steady: number; closed: boolean };
export type Action = "none" | "capture_front" | "capture_turn";

export const START: CheckState = { step: "look", steady: 0, closed: false };

const MIN_SIZE = 0.22; // face must fill about a quarter of the frame
const STEADY_FRAMES = 8;
const CLOSED = 0.5;
const OPEN = 0.2;
const TURNED = 0.22;
const FACING = 0.12;

export function advance(state: CheckState, r: FrameReading): { state: CheckState; action: Action } {
  if (state.step === "done") return { state, action: "none" };
  if (r.faces !== 1) return { state: { ...state, steady: 0 }, action: "none" };
  switch (state.step) {
    case "look": {
      const good = r.size >= MIN_SIZE && Math.abs(r.yaw) < FACING && r.blink < OPEN;
      const steady = good ? state.steady + 1 : 0;
      if (steady >= STEADY_FRAMES)
        return { state: { step: "blink", steady: 0, closed: false }, action: "capture_front" };
      return { state: { ...state, steady }, action: "none" };
    }
    case "blink": {
      if (!state.closed && r.blink >= CLOSED) return { state: { ...state, closed: true }, action: "none" };
      if (state.closed && r.blink <= OPEN)
        return { state: { step: "turn", steady: 0, closed: false }, action: "none" };
      return { state, action: "none" };
    }
    case "turn": {
      const turned = Math.abs(r.yaw) >= TURNED && r.blink < OPEN;
      const steady = turned ? state.steady + 1 : 0;
      if (steady >= 3) return { state: { step: "done", steady: 0, closed: false }, action: "capture_turn" };
      return { state: { ...state, steady }, action: "none" };
    }
  }
}

/**
 * Selfie upload size. The face fills at least MIN_SIZE of the frame width, so a 1024 px long side still
 * gives the server a face well over its 112 px faceprint crop, while two selfies stay small enough
 * (about 100-200 KB each) to upload quickly over 4G and to stay in server memory.
 */
export const SELFIE_EDGE = 1024;
export const SELFIE_QUALITY = 0.85;

export function selfieSize(width: number, height: number): { width: number; height: number } {
  const scale = Math.min(1, SELFIE_EDGE / Math.max(width, height, 1));
  return { width: Math.round(width * scale), height: Math.round(height * scale) };
}

/** The toast after a search. */
export function foundMessage(found: number): string {
  if (!found) return "Search finished.";
  return `Found ${found} ${found === 1 ? "photo" : "photos"} of you.`;
}

/** What went wrong sending the selfies, when the server didn't answer with its own message. */
export function uploadProblem(e: unknown): string {
  const name = e instanceof DOMException || e instanceof Error ? e.name : "";
  if (name === "TimeoutError" || name === "AbortError")
    return "The search took too long. Check your internet connection and try again.";
  if (typeof navigator !== "undefined" && navigator.onLine === false)
    return "You're offline. Connect to the internet and try again.";
  return "Couldn't send your selfie. Check your internet connection and try again.";
}

export const PROMPT: Record<Step, string> = {
  look: "Hold your phone at eye level and look straight at the camera.",
  blink: "Now blink once.",
  turn: "Turn your head slightly to one side.",
  done: "Got it. Finding your photos…",
};
