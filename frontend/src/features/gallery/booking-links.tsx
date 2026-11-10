"use client";

import { Copy, Heart, MessageCircle, QrCode, Eye, Users } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import { cn } from "@/lib/utils";

import { useGallery } from "./api";

function copy(text: string, what: string) {
  void navigator.clipboard.writeText(text).then(() => toast.success(`${what} copied`));
}

function whatsapp(phone: string | null | undefined, text: string) {
  return `https://wa.me/${(phone ?? "").replace(/\D/g, "")}?text=${encodeURIComponent(text)}`;
}

/**
 * The booking's links in one place, always visible above the tabs: the couple's selection link
 * (the one that lets them choose), the view-only link, the guest selfie link with its event code,
 * and the QR poster. Settings for them stay on the Gallery and Access tabs.
 */
export function BookingLinks({ orderId, bookingUrl }: { orderId: string; bookingUrl: string }) {
  const can = useCan();
  const gallery = useGallery(orderId);
  if (!can("media.manage") || !gallery.data) return null;
  const g = gallery.data;
  const couple = g.selectors.find((s) => s.is_primary);
  const others = g.selectors.length - (couple ? 1 : 0);

  return (
    <section
      aria-label="Links to share"
      className="bg-surface border-line shadow-card grid gap-px overflow-hidden rounded-2xl border lg:grid-cols-[1.4fr_1fr_1fr_auto]"
    >
      <div className="space-y-2 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <Heart className="text-burgundy size-4" aria-hidden />
          <p className="text-ink text-sm font-semibold">Couple&apos;s selection link</p>
          <Badge variant={g.published ? "success" : "neutral"}>
            {g.published ? "Shared" : "Not shared yet"}
          </Badge>
        </div>
        <p className="text-ink-soft text-caption">
          The only link that lets them choose photos.
          {others > 0 ? ` ${others} family ${others === 1 ? "link" : "links"} on the Gallery tab.` : ""}
        </p>
        {couple ? (
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onClick={() => copy(couple.link, "Selection link")}>
              <Copy data-icon="inline-start" aria-hidden /> Copy
            </Button>
            {couple.phone ? (
              <a
                href={whatsapp(
                  couple.phone,
                  `Your photos from ${g.title} are ready to choose: ${couple.link}`,
                )}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonVariants({ size: "sm", variant: "outline" })}
              >
                <MessageCircle data-icon="inline-start" aria-hidden /> WhatsApp
              </a>
            ) : (
              <span className="text-ink-muted text-caption self-center">
                Add the couple&apos;s mobile in Edit booking to send it on WhatsApp.
              </span>
            )}
          </div>
        ) : null}
      </div>

      <div className="border-line space-y-2 p-4 lg:border-l">
        <div className="flex items-center gap-2">
          <Eye className="text-burgundy size-4" aria-hidden />
          <p className="text-ink text-sm font-semibold">View-only link</p>
        </div>
        <p className="text-ink-soft text-caption">Shows the photos. Nobody can choose with it.</p>
        <Button size="sm" variant="outline" onClick={() => copy(g.view_link, "View-only link")}>
          <Copy data-icon="inline-start" aria-hidden /> Copy
        </Button>
      </div>

      <div className="border-line space-y-2 p-4 lg:border-l">
        <div className="flex items-center gap-2">
          <Users className="text-burgundy size-4" aria-hidden />
          <p className="text-ink text-sm font-semibold">Guest selfie link</p>
        </div>
        <p className="text-ink-soft text-caption">
          Event code <span className="text-ink font-medium tracking-wider tabular-nums">{g.guest_code}</span>
        </p>
        <Button size="sm" variant="outline" onClick={() => copy(g.guest_link, "Guest link")}>
          <Copy data-icon="inline-start" aria-hidden /> Copy
        </Button>
      </div>

      <div className={cn("border-line flex items-center p-4 lg:border-l")}>
        <Link href={`${bookingUrl}/poster`} className={buttonVariants({ size: "sm", variant: "outline" })}>
          <QrCode data-icon="inline-start" aria-hidden /> QR poster
        </Link>
      </div>
    </section>
  );
}
