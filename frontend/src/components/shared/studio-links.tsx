import { type LinkKind, SocialIcon } from "@/components/shared/social-icon";
import { cn } from "@/lib/utils";

type Link = { kind: LinkKind; label: string; url: string };

/**
 * A compact row of the studio's account logos, for the top of a page. Each logo is a labelled link.
 */
export function StudioLinkIcons({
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
    <ul aria-label={`${studioName} online`} className={cn("flex flex-wrap items-center gap-1.5", className)}>
      {links.map((l, i) => (
        <li key={`${l.kind}-${i}`}>
          <a
            href={l.url}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={`${studioName} on ${l.label}`}
            title={l.label}
            className="inline-flex size-11 items-center justify-center rounded-full border border-current/20 transition-colors hover:border-current/60"
          >
            <SocialIcon kind={l.kind} className="size-4.5" />
          </a>
        </li>
      ))}
    </ul>
  );
}
