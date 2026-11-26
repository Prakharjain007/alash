import { useSyncExternalStore } from "react";

/**
 * Prefers-reduced-motion that is hydration-safe: the server and the first client render both
 * assume motion is allowed, then React re-renders with the real preference. (motion's own
 * `useReducedMotion` reads the media query during the first client render, which can differ
 * from the server HTML.)
 */
const QUERY = "(prefers-reduced-motion: reduce)";

function subscribe(onChange: () => void) {
  const mq = window.matchMedia(QUERY);
  mq.addEventListener("change", onChange);
  return () => mq.removeEventListener("change", onChange);
}

export function useReducedMotionSafe() {
  return useSyncExternalStore(
    subscribe,
    () => window.matchMedia(QUERY).matches,
    () => false,
  );
}
