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

export const PROMPT: Record<Step, string> = {
  look: "Hold your phone at eye level and look straight at the camera.",
  blink: "Now blink once.",
  turn: "Turn your head slightly to one side.",
  done: "Got it. Finding your photos…",
};
