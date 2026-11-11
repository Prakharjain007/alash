import { cn } from "@/lib/utils";

type Link = { label: string; url: string };

/**
 * The studio's social accounts as plain links, on pages clients and guests see. Colour comes from the
 * page (studio gallery themes), so it inherits `currentColor`.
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
      className={cn("flex flex-col items-center gap-2 pt-6", className)}
    >
      <p className="text-sm">Follow {studioName}</p>
      <ul className="flex flex-wrap justify-center gap-x-5 gap-y-2">
        {links.map((l) => (
          <li key={l.url}>
            <a
              href={l.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 items-center text-sm font-medium underline underline-offset-4"
            >
              {l.label}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
