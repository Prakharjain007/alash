"use client";

import { Check, Copy, ExternalLink, LockKeyhole } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import type { S } from "@/features/studio-data";
import { formatDate } from "@/lib/format";

import { lastDay } from "./local-photos";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

/** The share's link with Copy, WhatsApp and Open, and what a person opening it can do. */
export function ShareLinkCard({ share }: { share: S["PhotoShareOut"] }) {
  const [copied, setCopied] = useState(false);
  const text = [
    share.message || `Here are your photos: ${share.title}.`,
    share.link,
    share.has_pin ? "It opens with the PIN we sent you." : null,
  ]
    .filter(Boolean)
    .join("\n\n");

  async function copy() {
    try {
      await navigator.clipboard.writeText(share.link);
      setCopied(true);
      toast.success("Link copied.");
      setTimeout(() => setCopied(false), 2000);
    } catch {
      toast.error("Couldn't copy. Select the link and copy it yourself.");
    }
  }

  return (
    <Panel className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        {share.expired ? (
          <Badge variant="danger">Ended</Badge>
        ) : (
          <Badge variant="success">Link works until {formatDate(lastDay(share.expires_at))}</Badge>
        )}
        {share.has_pin ? (
          <Badge variant="neutral">
            <LockKeyhole aria-hidden className="size-3" /> PIN needed
          </Badge>
        ) : (
          <Badge variant="neutral">Anyone with the link</Badge>
        )}
      </div>
      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          readOnly
          aria-label="Share link"
          value={share.link}
          onFocus={(e) => e.currentTarget.select()}
          className="border-line-strong bg-surface-sunken text-ink h-10 min-w-0 flex-1 rounded-lg border px-3 text-sm tabular-nums outline-none"
        />
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => void copy()} disabled={share.expired}>
            {copied ? <Check aria-hidden /> : <Copy aria-hidden />} Copy link
          </Button>
          <a
            href={`https://wa.me/?text=${encodeURIComponent(text)}`}
            target="_blank"
            rel="noreferrer"
            aria-disabled={share.expired}
            className={buttonVariants({ variant: "outline" })}
          >
            <WhatsAppIcon aria-hidden /> WhatsApp
          </a>
          <a
            href={share.link}
            target="_blank"
            rel="noreferrer"
            aria-label="Open the link"
            className={buttonVariants({ variant: "ghost", size: "icon" })}
          >
            <ExternalLink aria-hidden />
          </a>
        </div>
      </div>
      <p className="text-ink-soft text-caption">
        People with the link can view these photos and download web-size copies (2048 px). They can&apos;t
        choose photos, and the booking&apos;s album and selection aren&apos;t shown.
      </p>
    </Panel>
  );
}
