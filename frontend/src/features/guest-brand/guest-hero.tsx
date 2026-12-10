import { cn } from "@/lib/utils";

import { fontFaceCss, type PageLook, type WebFontFace } from "./look";

/** The @font-face rules a look needs; files come from our own origin, latin only, font-display: swap. */
export function GuestFonts({ faces }: { faces: WebFontFace[] }) {
  const css = fontFaceCss(faces);
  return css ? <style>{css}</style> : null;
}

/** Buttons in the studio's style, for everything inside: filled or outline, and its corners (pill too). */
export function guestButtons(buttons: PageLook["buttons"] | undefined) {
  // Full class names, so Tailwind finds them in the source.
  return cn(
    "[&_[data-slot=button]]:rounded-[var(--g-button-radius)]",
    buttons === "outline"
      ? "[&_[data-slot=button][data-variant=default]]:border-[1.5px] [&_[data-slot=button][data-variant=default]]:border-[var(--g-accent)] [&_[data-slot=button][data-variant=default]]:bg-transparent [&_[data-slot=button][data-variant=default]]:bg-none [&_[data-slot=button][data-variant=default]]:text-[var(--g-accent-text)]"
      : "[&_[data-slot=button][data-variant=default]]:bg-[var(--g-accent)] [&_[data-slot=button][data-variant=default]]:bg-none [&_[data-slot=button][data-variant=default]]:text-[var(--g-on-accent)]",
    "[&_[data-slot=button][data-variant=outline]]:border-[var(--g-line)] [&_[data-slot=button][data-variant=outline]]:bg-transparent [&_[data-slot=button][data-variant=outline]]:text-current",
  );
}

export type HeroContent = {
  studioName: string;
  title: string;
  welcome?: string | null;
  logoUrl?: string | null;
};

type HeroLook = Pick<PageLook, "hero" | "cover_fit" | "focal_x" | "focal_y"> & {
  cover_url: string | null;
  cover_small_url?: string | null;
};

/** The studio's brand: logo, else its name set in the second heading font. */
function Mark({ name, logoUrl, onCover }: { name: string; logoUrl?: string | null; onCover?: boolean }) {
  return logoUrl ? (
    // eslint-disable-next-line @next/next/no-img-element -- signed, re-encoded logo
    <img src={logoUrl} alt={name} decoding="async" className="h-11 max-w-[55%] object-contain @xl:h-12" />
  ) : (
    <p
      className={cn(
        "text-base font-semibold tracking-wide @xl:text-lg",
        onCover ? "text-[var(--g-on-scrim)]" : "text-[var(--g-ink)]",
      )}
      // a script face is unreadable this small, so the name uses the second heading font
      style={{ fontFamily: "var(--g-heading-2)" }}
    >
      {name}
    </p>
  );
}

function Title({
  as,
  children,
  size,
}: {
  as: "h1" | "p";
  children: React.ReactNode;
  size: "full" | "compact";
}) {
  const Tag = as;
  return (
    <Tag
      className={cn(
        "leading-[1.05] font-semibold text-balance",
        size === "full" ? "text-[2.5rem] @xl:text-[3.25rem]" : "text-[1.75rem] @xl:text-[2.125rem]",
      )}
      style={{ fontFamily: "var(--g-heading)" }}
    >
      {children}
    </Tag>
  );
}

/**
 * The top of every guest page, in the studio's look. `cover`: the photo fills the band and the title
 * sits on a scrim at the bottom: where the text is it is never lighter than `scrimFloor` (light text at
 * 4.5:1 even over a white outfit), whatever overlay the studio chose. `framed`: the title on the page, the photo in an
 * arch below. `minimal`: brand and title on the page, no photo. `full` on the welcome step; `compact`
 * while the guest is busy (selfie, results). Sizes follow the nearest @container (the page, or the
 * settings preview phone), so the preview matches a real phone.
 */
export function GuestHero({
  look,
  content,
  size,
  titleAsHeading,
}: {
  look: HeroLook;
  content: HeroContent;
  size: "full" | "compact";
  /** The welcome step's h1; elsewhere the page has its own h1 and the title is plain text. */
  titleAsHeading: boolean;
}) {
  const cover = size === "full" ? look.cover_url : (look.cover_small_url ?? look.cover_url);
  const hero = cover ? look.hero : "minimal";
  const position = `${look.focal_x}% ${look.focal_y}%`;
  const titleTag = titleAsHeading ? "h1" : "p";

  if (hero === "cover")
    return (
      <header
        className={cn(
          "relative isolate flex flex-col justify-between overflow-hidden bg-[var(--g-scrim)] text-[var(--g-on-scrim)]",
          size === "full" ? "min-h-[24rem] @xl:min-h-[28rem]" : "min-h-[12.5rem]",
        )}
      >
        {/* eslint-disable-next-line @next/next/no-img-element -- signed cover from our image route */}
        <img
          src={cover ?? ""}
          srcSet={
            look.cover_small_url && look.cover_url
              ? `${look.cover_small_url} 828w, ${look.cover_url} 1600w`
              : undefined
          }
          sizes="100vw"
          alt=""
          decoding="async"
          fetchPriority="high"
          className={cn(
            "absolute inset-0 -z-10 size-full",
            look.cover_fit === "contain" ? "object-contain" : "object-cover",
          )}
          style={{ objectPosition: position }}
        />
        <div
          aria-hidden
          className="absolute inset-0 -z-10"
          style={{
            background:
              "linear-gradient(to top, color-mix(in srgb, var(--g-scrim) var(--g-overlay-strong), transparent) 0%, color-mix(in srgb, var(--g-scrim) var(--g-overlay-strong), transparent) 45%, " +
              "color-mix(in srgb, var(--g-scrim) var(--g-overlay), transparent) 75%, " +
              "color-mix(in srgb, var(--g-scrim) var(--g-overlay-soft), transparent) 100%)",
          }}
        />
        <div className="mx-auto flex w-full max-w-3xl justify-center px-4 pt-6 @xl:px-6">
          <Mark name={content.studioName} logoUrl={content.logoUrl} onCover />
        </div>
        <div className="mx-auto w-full max-w-3xl space-y-2 px-4 pt-10 pb-7 @xl:px-6 @xl:pb-9">
          <Title as={titleTag} size={size}>
            {content.title}
          </Title>
          {content.welcome && size === "full" ? (
            <p className="max-w-prose text-base opacity-90">{content.welcome}</p>
          ) : null}
        </div>
      </header>
    );

  if (hero === "framed")
    return (
      <header className="mx-auto flex max-w-3xl flex-col items-center gap-5 px-4 pt-7 text-center @xl:px-6">
        <Mark name={content.studioName} logoUrl={content.logoUrl} />
        <div className="space-y-2">
          <Title as={titleTag} size={size}>
            {content.title}
          </Title>
          {content.welcome && size === "full" ? (
            <p className="mx-auto max-w-prose text-[var(--g-soft)]">{content.welcome}</p>
          ) : null}
        </div>
        {size === "full" ? (
          <div className="w-full max-w-sm rounded-t-full border border-[var(--g-line)] bg-[var(--g-tint)] p-2">
            {/* eslint-disable-next-line @next/next/no-img-element -- signed cover from our image route */}
            <img
              src={cover ?? ""}
              alt=""
              decoding="async"
              fetchPriority="high"
              className={cn(
                "aspect-[4/5] w-full rounded-t-full",
                look.cover_fit === "contain" ? "object-contain" : "object-cover",
              )}
              style={{ objectPosition: position }}
            />
          </div>
        ) : null}
      </header>
    );

  return (
    <header className="mx-auto flex max-w-3xl flex-col items-center gap-4 px-4 pt-7 text-center @xl:px-6">
      <Mark name={content.studioName} logoUrl={content.logoUrl} />
      {size === "full" ? (
        <div className="w-full space-y-2 border-y border-[var(--g-line)] py-6">
          <Title as={titleTag} size={size}>
            {content.title}
          </Title>
          {content.welcome ? (
            <p className="mx-auto max-w-prose text-[var(--g-soft)]">{content.welcome}</p>
          ) : null}
        </div>
      ) : titleAsHeading ? (
        <h1 className="sr-only">{content.title}</h1>
      ) : null}
    </header>
  );
}
