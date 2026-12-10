"use client";

import { ChevronDown, Copy, Eye, Heart, Link2, QrCode, Users } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { TONE_TILE } from "@/components/shared/tone";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import { cn } from "@/lib/utils";

import { useGallery } from "./api";
import { ShareLinkDialog, type ShareKind } from "./share-link-dialog";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

export function BookingLinks({ orderId, bookingUrl }: { orderId: string; bookingUrl: string }) {
  const can = useCan();
  const [open, setOpen] = useState(false);
  if (!can("media.manage")) return null;

  return (
    <details
      className="group border-line bg-surface shadow-card rounded-2xl border"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary className="text-ink flex min-h-12 cursor-pointer list-none items-center gap-2.5 rounded-xl px-4 py-2 text-sm font-semibold [&::-webkit-details-marker]:hidden">
        <span className={cn("flex size-8 items-center justify-center rounded-lg", TONE_TILE.peacock)}>
          <Link2 className="size-4" aria-hidden />
        </span>
        Share gallery links
        <ChevronDown className="text-ink-muted ml-auto size-4 group-open:rotate-180" aria-hidden />
      </summary>
      {open ? <SharingOptions orderId={orderId} bookingUrl={bookingUrl} /> : null}
    </details>
  );
}

function SharingOptions({ orderId, bookingUrl }: { orderId: string; bookingUrl: string }) {
  const gallery = useGallery(orderId);
  const [sharing, setSharing] = useState<ShareKind | null>(null);

  if (gallery.isPending)
    return (
      <p role="status" className="text-ink-soft px-4 pb-4 text-sm">
        Loading gallery links…
      </p>
    );
  if (gallery.isError) {
    return (
      <div className="flex flex-wrap items-center gap-3 px-4 pb-4 text-sm">
        <p role="alert">Couldn&apos;t load gallery links.</p>
        <Button variant="outline" size="sm" onClick={() => void gallery.refetch()}>
          Try again
        </Button>
      </div>
    );
  }

  const g = gallery.data;
  const couple = g.selectors.find((selector) => selector.is_primary);
  const options = [
    {
      kind: "selection",
      title: "Couple’s selection",
      icon: Heart,
      link: couple?.link,
      description: "Lets the couple choose photos for their album.",
      tone: "brand",
    },
    {
      kind: "view",
      title: "View-only gallery",
      icon: Eye,
      link: g.view_link,
      description: "Lets family and friends view the gallery.",
      tone: "gold",
    },
    {
      kind: "guests",
      title: "Guest selfie search",
      icon: Users,
      link: g.guest_link,
      description: "Lets guests find their photos with a selfie.",
      tone: "peacock",
    },
  ] as const;

  async function copyLink(link: string, title: string) {
    try {
      await navigator.clipboard.writeText(link);
      toast.success(`${title} link copied`);
    } catch {
      toast.error("Couldn’t copy the link. Open Message to share it.");
    }
  }

  return (
    <>
      <ul className="border-line grid gap-3 border-t p-3 sm:grid-cols-2 sm:p-4 lg:grid-cols-3">
        {options.map(({ kind, title, icon: Icon, link, description, tone }) => (
          <li
            key={kind}
            className="border-line bg-hero shadow-card flex min-w-0 flex-col gap-3 rounded-2xl border p-4"
          >
            <div className="flex items-start gap-3">
              <span
                className={cn(
                  "flex size-11 shrink-0 items-center justify-center rounded-xl",
                  TONE_TILE[tone],
                )}
              >
                <Icon className="size-5" aria-hidden />
              </span>
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-subsection text-ink font-semibold">{title}</h3>
                  {kind === "selection" ? (
                    <Badge variant={g.published ? "success" : "neutral"}>
                      {g.published ? "Published" : "Unpublished"}
                    </Badge>
                  ) : null}
                </div>
                <p className="text-ink-soft text-sm">{description}</p>
              </div>
            </div>
            {kind === "guests" ? (
              <p className="text-ink-soft text-sm">
                Event code <strong className="text-ink tracking-wider tabular-nums">{g.guest_code}</strong>
                <span className="text-ink-muted block text-xs">
                  Guests without a camera app type this on the guest page. It isn’t a PIN.
                </span>
              </p>
            ) : null}
            {kind === "selection" && !link ? (
              <Link
                className={buttonVariants({ variant: "outline", className: "mt-auto min-h-11 w-fit" })}
                href={`${bookingUrl}?tab=gallery&step=selection`}
              >
                Set up album selection
              </Link>
            ) : null}
            {link ? (
              <div className="mt-auto flex flex-wrap gap-2 pt-1">
                <Button
                  className="min-h-11"
                  size="sm"
                  variant="outline"
                  onClick={() => setSharing(kind)}
                  aria-label={`Message with ${title} link`}
                >
                  <WhatsAppIcon data-icon="inline-start" aria-hidden /> Message
                </Button>
                <Button
                  className="min-h-11"
                  size="sm"
                  variant="ghost"
                  onClick={() => void copyLink(link, title)}
                  aria-label={`Copy ${title} link`}
                >
                  <Copy data-icon="inline-start" aria-hidden /> Copy link
                </Button>
                {kind === "guests" ? (
                  <Link
                    href={`${bookingUrl}/poster`}
                    className={buttonVariants({ size: "sm", variant: "ghost", className: "min-h-11" })}
                  >
                    <QrCode data-icon="inline-start" aria-hidden /> QR poster
                  </Link>
                ) : null}
              </div>
            ) : null}
          </li>
        ))}
      </ul>
      <ShareLinkDialog
        gallery={g}
        kind={sharing}
        link={options.find((option) => option.kind === sharing)?.link ?? ""}
        phone={sharing === "selection" ? couple?.phone : null}
        recipientName={sharing === "guests" ? null : couple?.name}
        onOpenChange={(isOpen) => !isOpen && setSharing(null)}
      />
    </>
  );
}
