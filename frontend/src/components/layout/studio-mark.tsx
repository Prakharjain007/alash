"use client";

import { useStudio } from "@/features/studio-data";
import { cn } from "@/lib/utils";

/**
 * The active studio's logo for the sidebar, on an ivory tile so any logo reads on oxblood.
 * Falls back to the studio's initial while loading or when no logo is uploaded.
 */
export function StudioMark({ name, className }: { name: string; className?: string }) {
  const studio = useStudio();
  const logo = studio.data?.logo_url;
  return (
    <span
      className={cn(
        "flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-xl",
        logo ? "bg-paper p-1" : "text-champagne-light font-display bg-white/10 text-xl font-semibold",
        className,
      )}
    >
      {logo ? (
        // Logos are short-lived signed URLs from our storage, so next/image's optimiser isn't used.
        // eslint-disable-next-line @next/next/no-img-element
        <img src={logo} alt={`${name} logo`} className="size-full object-contain" />
      ) : (
        <span aria-hidden>{name.trim().charAt(0).toUpperCase() || "S"}</span>
      )}
    </span>
  );
}
