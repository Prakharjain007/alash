"use client";

import { ChevronDown, Copy, Eye, Heart, Link2, MessageCircle, QrCode, Users } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";

import { useGallery } from "./api";
import { ShareLinkDialog, type ShareKind } from "./share-link-dialog";

export function BookingLinks({ orderId, bookingUrl }: { orderId: string; bookingUrl: string }) {
  const can = useCan();
  const [open, setOpen] = useState(false);
  if (!can("media.manage")) return null;

  return (
    <details
      className="group border-line bg-surface rounded-xl border"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary className="text-ink flex min-h-12 cursor-pointer list-none items-center gap-2.5 rounded-xl px-4 py-2 text-sm font-semibold [&::-webkit-details-marker]:hidden">
        <Link2 className="size-4" aria-hidden />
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
    },
    {
      kind: "view",
      title: "View-only gallery",
      icon: Eye,
      link: g.view_link,
      description: "Lets recipients view the gallery.",
    },
    {
      kind: "guests",
      title: "Guest selfie search",
      icon: Users,
      link: g.guest_link,
      description: "Lets guests find their photos with a selfie.",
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
      <ul className="border-line divide-line divide-y border-t">
        {options.map(({ kind, title, icon: Icon, link, description }) => (
          <li key={kind} className="flex flex-wrap items-center justify-between gap-x-5 gap-y-3 px-4 py-3">
            <div className="flex min-w-0 items-start gap-2.5">
              <Icon className="text-burgundy mt-0.5 size-4 shrink-0" aria-hidden />
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-ink text-sm font-semibold">{title}</h3>
                  {kind === "selection" ? (
                    <Badge variant={g.published ? "success" : "neutral"}>
                      {g.published ? "Published" : "Unpublished"}
                    </Badge>
                  ) : null}
                </div>
                <p className="text-ink-soft text-sm">{description}</p>
                {kind === "guests" ? (
                  <p className="text-ink-soft text-sm">
                    Event code{" "}
                    <strong className="text-ink tracking-wider tabular-nums">{g.guest_code}</strong>
                  </p>
                ) : null}
                {kind === "selection" && !link ? (
                  <Link
                    className="text-burgundy text-sm underline"
                    href={`${bookingUrl}?tab=gallery&step=selection`}
                  >
                    Set up album selection
                  </Link>
                ) : null}
              </div>
            </div>
            {link ? (
              <div className="flex flex-wrap gap-2">
                <Button
                  className="min-h-11"
                  size="sm"
                  variant="outline"
                  onClick={() => void copyLink(link, title)}
                  aria-label={`Copy ${title} link`}
                >
                  <Copy data-icon="inline-start" aria-hidden /> Copy link
                </Button>
                <Button
                  className="min-h-11"
                  size="sm"
                  variant="outline"
                  onClick={() => setSharing(kind)}
                  aria-label={`Message with ${title} link`}
                >
                  <MessageCircle data-icon="inline-start" aria-hidden /> Message
                </Button>
                {kind === "guests" ? (
                  <Link
                    href={`${bookingUrl}/poster`}
                    className={buttonVariants({ size: "sm", variant: "outline", className: "min-h-11" })}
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
