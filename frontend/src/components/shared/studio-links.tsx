import { type LinkKind, SocialIcon } from "@/components/shared/social-icon";
import { cn } from "@/lib/utils";

type Link = { kind: LinkKind; label: string; url: string };

/**
 * The studio's WhatsApp, social accounts and custom links, each with its logo, on pages clients and
 * guests see. Colour comes from the page (studio gallery themes), so it inherits `currentColor`.
 */
export function StudioLinks({
  studioName,
  links,
  className,
}: {
  studioName: string;
  links: Link[] | undefined;
  className?: string;
}) {
  if (!links?.length) return null;
  return (
    <nav
      aria-label={`${studioName} online`}
      className={cn("flex flex-col items-center gap-3 pt-6", className)}
    >
      <p className="text-sm">Follow {studioName}</p>
      <ul className="flex flex-wrap justify-center gap-2">
        {links.map((l) => (
          <li key={l.url}>
            <a
              href={l.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 items-center gap-2 rounded-full border border-current/25 px-4 text-sm font-medium transition-colors hover:border-current/60"
            >
              <SocialIcon kind={l.kind} className="size-4.5" />
              {l.label}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
