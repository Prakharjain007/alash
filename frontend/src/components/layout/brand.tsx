import Link from "next/link";

import { PRODUCT_NAME } from "@/lib/brand";
import { cn } from "@/lib/utils";

/**
 * The platform mark: a film slate (clapperboard), drawn as a single line with the clapper open.
 * It stands for planning and running shoots. It takes `currentColor`, so the caller picks the
 * token: champagne on oxblood, champagne-deep on light surfaces.
 */
export function SlateGlyph({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      className={cn("shrink-0", className)}
    >
      <path d="M4.2 10.3 24.8 4.8l.8 2.9L5 13.2Z" />
      <path d="M11.2 11.5l1.7-3.5M17.8 9.8l1.7-3.6" />
      <path d="M5 13.2v2.3" />
      <path d="M5 15.5h22V25a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2Z" />
      <path d="M5 19h22M11 19l2-3.5M18 19l2-3.5" />
    </svg>
  );
}

/**
 * Mark + wordmark. `onDark` for oxblood surfaces (champagne mark, ivory word), otherwise
 * champagne-deep mark and espresso word on ivory. Cormorant only at 20px and above.
 */
export function BrandLockup({
  onDark = false,
  size = "md",
  href,
  className,
}: {
  onDark?: boolean;
  size?: "sm" | "md" | "lg";
  href?: string;
  className?: string;
}) {
  const body = (
    <>
      <SlateGlyph
        className={cn(
          size === "sm" ? "size-5" : size === "md" ? "size-7" : "size-9",
          onDark ? "text-champagne" : "text-champagne-deep",
        )}
      />
      <span
        className={cn(
          "font-display leading-none font-semibold",
          size === "sm" ? "text-xl" : size === "md" ? "text-2xl" : "text-3xl",
          onDark ? "text-paper" : "text-ink",
        )}
      >
        {PRODUCT_NAME}
      </span>
    </>
  );
  const classes = cn("inline-flex items-center gap-2", className);
  return href ? (
    <Link href={href} className={classes}>
      {body}
    </Link>
  ) : (
    <span className={classes}>{body}</span>
  );
}

/**
 * The quiet platform credit at the foot of client and guest pages. Inherits the page's colour
 * (gallery themes set their own), so it never competes with the studio's branding. It links to
 * sign-up, so a studio that sees it on a gallery can start its own.
 */
export function PoweredBy({ className, whiteLabel = false }: { className?: string; whiteLabel?: boolean }) {
  // White label: the studio's pages carry only the studio's brand; the privacy link stays.
  return (
    <p className={cn("flex flex-wrap items-center justify-center gap-x-4 gap-y-1 py-6 text-xs", className)}>
      {whiteLabel ? null : (
        <Link
          href="/register"
          className="inline-flex min-h-9 items-center gap-2 rounded-full border border-current/20 px-3.5 py-1.5 opacity-80 transition-opacity hover:opacity-100"
        >
          <SlateGlyph className="size-4" />
          <span>
            Made with <span className="font-semibold">{PRODUCT_NAME}</span>
          </span>
        </Link>
      )}
      <Link href="/privacy" className="opacity-70 transition-opacity hover:opacity-100">
        Privacy
      </Link>
    </p>
  );
}
