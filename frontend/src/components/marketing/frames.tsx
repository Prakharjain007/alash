import Image from "next/image";
import type { ReactNode } from "react";

import { SCREENS, type ScreenKey } from "@/features/marketing/site";
import { cn } from "@/lib/utils";

/**
 * Device chrome for product shots on the canvas background. Either pass `screen` (a real app
 * screenshot from SCREENS) or `children` (a screen drawn in code, for photo-led views we never
 * screenshot). The app itself is light (Oxblood), so the shots sit in dark glass chrome.
 */

export function BrowserFrame({
  screen,
  children,
  url = "app.studioslate.in",
  priority = false,
  className,
}: {
  screen?: ScreenKey;
  children?: ReactNode;
  url?: string;
  priority?: boolean;
  className?: string;
}) {
  const shot = screen ? SCREENS[screen] : null;
  return (
    <figure
      className={cn(
        "bg-canvas-raised border-canvas-line shadow-overlay overflow-hidden rounded-2xl border",
        className,
      )}
    >
      <div className="border-canvas-line flex items-center gap-3 border-b px-4 py-2.5" aria-hidden>
        <span className="flex gap-1.5">
          <span className="bg-canvas-line/70 size-2.5 rounded-full" />
          <span className="bg-site-accent/70 size-2.5 rounded-full" />
          <span className="bg-fg-muted/60 size-2.5 rounded-full" />
        </span>
        <span className="bg-canvas text-fg-muted mx-auto rounded-full px-4 py-0.5 text-xs">{url}</span>
        <span className="w-10" />
      </div>
      {shot ? (
        <Image
          src={shot.src}
          width={shot.width}
          height={shot.height}
          alt={shot.alt}
          priority={priority}
          sizes="(min-width: 1280px) 1200px, 100vw"
          className="bg-paper block h-auto w-full"
        />
      ) : (
        <div className="bg-paper text-ink">{children}</div>
      )}
    </figure>
  );
}

export function PhoneFrame({
  screen,
  children,
  priority = false,
  className,
}: {
  screen?: ScreenKey;
  children?: ReactNode;
  priority?: boolean;
  className?: string;
}) {
  const shot = screen ? SCREENS[screen] : null;
  return (
    <figure
      className={cn(
        "bg-ink shadow-overlay relative mx-auto w-full max-w-[18rem] rounded-[2.5rem] p-2.5",
        className,
      )}
    >
      <span
        aria-hidden
        className="bg-ink absolute top-4 left-1/2 z-10 h-5 w-20 -translate-x-1/2 rounded-full"
      />
      <div className="bg-paper text-ink overflow-hidden rounded-[2rem]">
        {shot ? (
          <Image
            src={shot.src}
            width={shot.width}
            height={shot.height}
            alt={shot.alt}
            priority={priority}
            sizes="288px"
            className="block h-auto w-full"
          />
        ) : (
          <div className="aspect-[390/844] overflow-hidden">{children}</div>
        )}
      </div>
    </figure>
  );
}
