import { cn } from "@/lib/utils";

/**
 * Background texture for the marketing site: a fine dot grid or line grid that fades towards the
 * edges. Decorative (aria-hidden) and positioned inside a `relative isolate` parent.
 */
export function PatternBackdrop({
  kind = "dots",
  className,
}: {
  kind?: "dots" | "grid";
  className?: string;
}) {
  return (
    <div
      aria-hidden
      className={cn(
        "mask-fade pointer-events-none absolute inset-0 -z-10",
        kind === "dots" ? "bg-dots" : "bg-grid",
        className,
      )}
    />
  );
}
