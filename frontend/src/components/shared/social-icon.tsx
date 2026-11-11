import { Globe, Link2 } from "lucide-react";
import { siFacebook, siInstagram, siWhatsapp, siYoutube, type SimpleIcon } from "simple-icons";

import { cn } from "@/lib/utils";

export type LinkKind = "whatsapp" | "instagram" | "facebook" | "youtube" | "website" | "other";

const BRANDS: Partial<Record<LinkKind, SimpleIcon>> = {
  whatsapp: siWhatsapp,
  instagram: siInstagram,
  facebook: siFacebook,
  youtube: siYoutube,
};

/**
 * The real logo for a studio's account (from Simple Icons, CC0), drawn in the surrounding text
 * colour so it sits inside the studio's gallery theme. Websites and custom links get a neutral icon.
 */
export function SocialIcon({ kind, className }: { kind: LinkKind; className?: string }) {
  const brand = BRANDS[kind];
  if (!brand) {
    const Icon = kind === "website" ? Globe : Link2;
    return <Icon className={cn("size-5", className)} aria-hidden />;
  }
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" className={cn("size-5", className)} aria-hidden>
      <path d={brand.path} />
    </svg>
  );
}
