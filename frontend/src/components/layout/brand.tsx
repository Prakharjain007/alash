import Link from "next/link";

import { PRODUCT_NAME } from "@/lib/brand";
import { cn } from "@/lib/utils";

/**
 * The platform mark: a kalash, the brass pot that opens an Indian wedding, drawn as a single line
 * (round body, sacred thread across it, rim and three mango leaves). It takes `currentColor`, so
 * the caller picks the token: champagne on oxblood, champagne-deep on light surfaces.
 */
export function KalashGlyph({ className }: { className?: string }) {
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
      <path d="M16 9.6C14.5 7.3 14.7 4.9 16 3c1.3 1.9 1.5 4.3 0 6.6Z" />
      <path d="M15.1 9.4c-2.6-.7-4.3-2.4-4.9-4.8 2.3.3 4.1 2 4.9 4.8Z" />
      <path d="M16.9 9.4c2.6-.7 4.3-2.4 4.9-4.8-2.3.3-4.1 2-4.9 4.8Z" />
      <path d="M12.4 9.9h7.2" />
      <path d="M13.5 9.9c0 1.2-.5 1.9-1.2 2.5M18.5 9.9c0 1.2.5 1.9 1.2 2.5" />
      <path d="M16 12.2c-5.4 0-8.5 3.4-8.5 7.4 0 4.4 4 7.4 8.5 7.4s8.5-3 8.5-7.4c0-4-3.1-7.4-8.5-7.4Z" />
      <path d="M8.3 17.6c4.6 1.7 10.8 1.7 15.4 0" />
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
      <KalashGlyph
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
 * (gallery themes set their own), so it never competes with the studio's branding.
 */
export function PoweredBy({ className }: { className?: string }) {
  return (
    <p className={cn("flex justify-center py-6 text-xs", className)}>
      <Link
        href="/"
        className="inline-flex items-center gap-1.5 opacity-70 transition-opacity hover:opacity-100"
      >
        <KalashGlyph className="size-4" />
        <span>Made with {PRODUCT_NAME}</span>
      </Link>
    </p>
  );
}
