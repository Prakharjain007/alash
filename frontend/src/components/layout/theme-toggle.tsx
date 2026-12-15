"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useSyncExternalStore } from "react";

import { cn } from "@/lib/utils";

const noop = () => () => {};

/**
 * Light / dark switch for the whole app. The choice is kept in localStorage by next-themes and
 * applied (as .dark on <html>) before the page paints, so every page, signed in or public, follows it.
 */
export function ThemeToggle({
  className,
  iconOnly = false,
  compact = false,
}: {
  className?: string;
  /** A round icon button (marketing header). */
  iconOnly?: boolean;
  /** The collapsed sidebar rail: the sidebar row without its label. */
  compact?: boolean;
}) {
  const { resolvedTheme, setTheme } = useTheme();
  // The theme is only known in the browser: render the light label on the server, then the real one.
  const mounted = useSyncExternalStore(
    noop,
    () => true,
    () => false,
  );
  const dark = mounted && resolvedTheme === "dark";
  const label = dark ? "Light theme" : "Dark theme";
  return (
    <button
      type="button"
      onClick={() => setTheme(dark ? "light" : "dark")}
      aria-label={iconOnly || compact ? label : undefined}
      title={iconOnly || compact ? label : undefined}
      className={cn(
        iconOnly
          ? "grid size-11 shrink-0 place-items-center rounded-full transition-colors"
          : "text-paper/80 hover:text-paper flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-sm hover:bg-white/8 md:min-h-9",
        compact && "justify-center px-0",
        className,
      )}
    >
      {/* The page swaps colours instantly (no transitions), so the icon uses a keyframe animation:
          a new key replays it, and the sun or moon spins and grows into place. */}
      {dark ? (
        <Sun
          key="sun"
          className="animate-in spin-in-90 zoom-in-50 fade-in-0 size-4 duration-500"
          aria-hidden
        />
      ) : (
        <Moon
          key="moon"
          className="animate-in spin-in-90 zoom-in-50 fade-in-0 size-4 duration-500"
          aria-hidden
        />
      )}
      {iconOnly || compact ? null : label}
    </button>
  );
}
