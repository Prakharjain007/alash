"use client";

import { Check, Copy, MessageCircle, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button, buttonVariants } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useStudio, type S } from "@/features/studio-data";
import { formatDate, whatsappLink } from "@/lib/format";
import { fillTemplate, firstName, templateFor, type TemplateKey } from "@/lib/message-templates";

export type ShareKind = "selection" | "view" | "guests";

const TITLE: Record<ShareKind, string> = {
  selection: "Share the selection link",
  view: "Share the view-only link",
  guests: "Share the guest selfie link",
};

/** What a person opening this link can and can't do, from the gallery's current settings. */
function rules(g: S["GalleryOut"], kind: ShareKind): { on: boolean; text: string }[] {
  const access =
    g.access_mode === "pin"
      ? {
          on: g.pin_set,
          text: g.pin_set ? "Opens with the PIN you set" : "No PIN set yet: set one in Gallery settings",
        }
      : { on: true, text: "Opens with the album ID and the shoot date" };
  const out = [access];
  if (kind === "selection") {
    out.push({
      on: g.selection_enabled,
      text: g.selection_enabled ? "They can choose photos" : "Choosing is switched off",
    });
    if (g.pick_limit) out.push({ on: true, text: `Up to ${g.pick_limit} picks` });
    if (g.selection_deadline)
      out.push({ on: true, text: `Choosing closes on ${formatDate(g.selection_deadline)}` });
    out.push({ on: g.client_downloads, text: g.client_downloads ? "They can download" : "No downloads" });
  } else if (kind === "view") {
    out.push({ on: false, text: "Nobody can choose with this link" });
    out.push({ on: g.client_downloads, text: g.client_downloads ? "Downloads allowed" : "No downloads" });
  } else {
    out.push({
      on: true,
      text: "Guests agree to the consent note, take a selfie and see only their own photos",
    });
    out.push({
      on: g.guest_downloads,
      text: g.guest_downloads ? "Guests can download" : "Guests can't download",
    });
  }
  out.push({ on: g.watermark, text: g.watermark ? "Watermarked" : "No watermark" });
  out.push({
    on: g.screenshot_protection,
    text: g.screenshot_protection ? "Screenshot protection on" : "Screenshot protection off",
  });
  out.push({ on: true, text: `The gallery stays open until ${formatDate(g.expires_at)}` });
  if (!g.published) out.unshift({ on: false, text: "Not published yet: the link shows a waiting page" });
  return out;
}

const TEMPLATE_KEY: Record<ShareKind, TemplateKey> = {
  selection: "gallery_selection",
  view: "gallery_view",
  guests: "guest_link",
};

function defaultMessage(
  g: S["GalleryOut"],
  kind: ShareKind,
  link: string,
  template: string,
  extra: { studio?: string | null; name?: string | null },
): string {
  return fillTemplate(template, {
    studio: extra.studio,
    name: firstName(extra.name),
    booking: g.title,
    link,
    picks: g.pick_limit ? String(g.pick_limit) : null,
    deadline: g.selection_deadline ? formatDate(g.selection_deadline) : null,
    code: g.guest_code,
  });
}

export function ShareLinkDialog({
  gallery,
  kind,
  link,
  phone,
  recipientName,
  onOpenChange,
}: {
  gallery: S["GalleryOut"];
  kind: ShareKind | null;
  link: string;
  phone?: string | null;
  recipientName?: string | null;
  onOpenChange: (open: boolean) => void;
}) {
  const [edited, setEdited] = useState<Partial<Record<ShareKind, string>>>({});
  const studio = useStudio().data;
  if (!kind) return null;
  const template = templateFor(studio?.message_templates, TEMPLATE_KEY[kind]);
  const message =
    edited[kind] ??
    defaultMessage(gallery, kind, link, template, { studio: studio?.name, name: recipientName });
  return (
    <Dialog open={kind !== null} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{TITLE[kind]}</DialogTitle>
          <DialogDescription>
            Check what the link allows, then copy the message or send it on WhatsApp.
          </DialogDescription>
        </DialogHeader>
        <section aria-label="What this link allows" className="border-line bg-surface rounded-lg border p-3">
          <ul className="space-y-1 text-sm">
            {rules(gallery, kind).map((r) => (
              <li key={r.text} className="flex items-start gap-2">
                {r.on ? (
                  <Check className="text-success mt-0.5 size-4 shrink-0" aria-hidden />
                ) : (
                  <X className="text-ink-muted mt-0.5 size-4 shrink-0" aria-hidden />
                )}
                <span className={r.on ? "text-ink" : "text-ink-soft"}>{r.text}</span>
              </li>
            ))}
          </ul>
        </section>
        <div className="space-y-1.5">
          <Label htmlFor="share-message">Message</Label>
          <Textarea
            id="share-message"
            rows={5}
            value={message}
            onChange={(e) => setEdited((prev) => ({ ...prev, [kind]: e.target.value }))}
          />
        </div>
        <DialogFooter>
          <Button
            type="button"
            variant="outline"
            onClick={() =>
              navigator.clipboard
                .writeText(message)
                .then(() => toast.success("Message copied"))
                .catch(() => toast.error("Couldn't copy. Select the text instead."))
            }
          >
            <Copy data-icon="inline-start" aria-hidden /> Copy message
          </Button>
          <a
            href={whatsappLink(phone ?? "", message)}
            target="_blank"
            rel="noopener noreferrer"
            className={buttonVariants()}
          >
            <MessageCircle data-icon="inline-start" aria-hidden />
            {phone ? "Send on WhatsApp" : "Open WhatsApp"}
          </a>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
