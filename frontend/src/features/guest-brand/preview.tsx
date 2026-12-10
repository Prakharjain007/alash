import { PoweredBy } from "@/components/layout/brand";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

import { GuestFonts, GuestHero, guestButtons } from "./guest-hero";
import { lookVars, type PageLook } from "./look";

/** Placeholder tiles in the preview: shapes only, never photos. */
const TILES = ["4 / 5", "1 / 1", "3 / 4", "4 / 3", "1 / 1", "4 / 5", "3 / 2"];

/**
 * A phone-sized guest page drawn from the look being edited: the hero, the welcome card and a photo
 * grid of placeholder tiles. It is a picture of the page, so it takes no focus and no clicks.
 */
export function GuestPreview({
  look,
  studioName,
  title,
  logoUrl,
  whiteLabel,
}: {
  look: PageLook;
  studioName: string;
  title: string;
  logoUrl: string | null;
  whiteLabel: boolean;
}) {
  return (
    <figure className="space-y-2">
      <div className="border-line bg-surface shadow-card mx-auto w-[18.5rem] rounded-[2.25rem] border p-2.5">
        <div
          inert
          className={cn(
            "@container relative h-[34rem] overflow-y-auto overscroll-contain rounded-[1.75rem] bg-[var(--g-bg)] text-[var(--g-ink)]",
            "[&_h2]:[font-family:var(--g-heading-2)]",
            guestButtons(look.buttons),
          )}
          style={{ ...lookVars(look.palette, look, look.overlay), fontFamily: "var(--g-body)" }}
        >
          <GuestFonts faces={look.fonts} />
          <GuestHero
            look={look}
            content={{
              studioName: look.display_name || studioName,
              title: look.event_title || title,
              welcome: look.welcome,
              logoUrl: look.logo_url ?? logoUrl,
            }}
            size="full"
            titleAsHeading={false}
          />
          <div className="space-y-5 px-4 pt-5 pb-2">
            <ol className="grid grid-cols-3 gap-1.5" aria-hidden>
              {[0, 1, 2].map((i) => (
                <li
                  key={i}
                  className={cn("h-1 rounded-full", i === 0 ? "bg-[var(--g-accent)]" : "bg-[var(--g-tint)]")}
                />
              ))}
            </ol>
            <div className="space-y-3 rounded-[var(--g-radius)] border border-[var(--g-line)] bg-[var(--g-surface)] p-4">
              <h2 className="text-lg font-semibold">Find your photos</h2>
              <p className="text-sm text-[var(--g-soft)]">
                Take a selfie and see every photo you&apos;re in.
              </p>
              <Button className="h-11 w-full" tabIndex={-1}>
                Agree and continue
              </Button>
              <p className="text-caption font-medium text-[var(--g-accent-text)]">
                Read how your selfie is used
              </p>
            </div>
            <h2 className="text-lg font-semibold">
              Your photos <span className="text-[var(--g-soft)] tabular-nums">24</span>
            </h2>
            <div
              className={cn(
                look.grid === "masonry"
                  ? "columns-2 gap-1.5"
                  : look.grid === "editorial"
                    ? "grid grid-cols-2 gap-1.5"
                    : "grid grid-cols-3 gap-1",
              )}
            >
              {TILES.map((shape, i) => (
                <div
                  key={i}
                  className={cn(
                    "rounded-[var(--g-photo-radius)]",
                    look.grid === "masonry" && "mb-1.5",
                    look.grid === "editorial" && i % 5 === 0 && "col-span-2",
                  )}
                  style={{
                    aspectRatio:
                      look.grid === "masonry"
                        ? shape
                        : look.grid === "editorial"
                          ? i % 5 === 0
                            ? "3 / 2"
                            : "4 / 5"
                          : "1 / 1",
                    background: `linear-gradient(${140 + i * 25}deg, var(--g-tint), color-mix(in srgb, var(--g-accent) ${18 + (i % 3) * 8}%, var(--g-tint)))`,
                  }}
                />
              ))}
            </div>
            <PoweredBy className="py-3 text-[var(--g-soft)]" whiteLabel={whiteLabel} />
          </div>
        </div>
      </div>
      <figcaption className="text-ink-muted text-caption text-center">
        Preview on a phone. Photo tiles stand in for the guest&apos;s photos.
      </figcaption>
    </figure>
  );
}
