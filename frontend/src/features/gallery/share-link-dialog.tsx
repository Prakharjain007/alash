"use client";

import { Check, Copy, TriangleAlert, X } from "lucide-react";
import { useState, type ReactNode } from "react";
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useStudio, type S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { formatDate, whatsappLink } from "@/lib/format";
import { fillTemplate, firstName, templateFor, type TemplateKey } from "@/lib/message-templates";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

import { useUpdateGallery } from "./api";

export type ShareKind = "selection" | "view" | "guests";

const TITLE: Record<ShareKind, string> = {
  selection: "Share the selection link",
  view: "Share the view-only link",
  guests: "Share the guest selfie link",
};

const B = ({ children }: { children: ReactNode }) => (
  <strong className="text-ink font-semibold">{children}</strong>
);

/** What a person opening this link can and can't do, from the gallery's current settings. */
function rules(g: S["GalleryOut"], kind: ShareKind): { key: string; on: boolean; text: ReactNode }[] {
  const out: { key: string; on: boolean; text: ReactNode }[] = [];
  out.push(
    g.access_mode === "pin"
      ? {
          key: "access",
          on: g.pin_set,
          text: g.pin_set ? (
            <>
              Opens with the <B>PIN</B> you set
            </>
          ) : (
            "No PIN set yet"
          ),
        }
      : {
          key: "access",
          on: true,
          text: (
            <>
              Opens with the <B>album ID</B> and the <B>shoot date</B>
            </>
          ),
        },
  );
  if (kind === "selection") {
    out.push({
      key: "choose",
      on: g.selection_enabled,
      text: g.selection_enabled ? "They can choose photos" : "Choosing is switched off",
    });
    if (g.pick_limit)
      out.push({
        key: "picks",
        on: true,
        text: (
          <>
            Up to <B>{g.pick_limit} picks</B>
          </>
        ),
      });
    if (g.selection_deadline)
      out.push({
        key: "deadline",
        on: true,
        text: (
          <>
            Choosing closes on <B>{formatDate(g.selection_deadline)}</B>
          </>
        ),
      });
    out.push({
      key: "dl",
      on: g.client_downloads,
      text: g.client_downloads ? "They can download" : "No downloads",
    });
  } else if (kind === "view") {
    out.push({ key: "choose", on: false, text: "Nobody can choose with this link" });
    out.push({
      key: "dl",
      on: g.client_downloads,
      text: g.client_downloads ? "Downloads allowed" : "No downloads",
    });
  } else {
    out.push({
      key: "consent",
      on: true,
      text: "Guests agree to the consent note, take a selfie and see only their own photos",
    });
    out.push({
      key: "dl",
      on: g.guest_downloads,
      text: g.guest_downloads ? "Guests can download" : "Guests can't download",
    });
  }
  out.push({ key: "wm", on: g.watermark, text: g.watermark ? "Watermarked" : "No watermark" });
  out.push({
    key: "shot",
    on: g.screenshot_protection,
    text: g.screenshot_protection ? "Screenshot protection on" : "Screenshot protection off",
  });
  out.push({
    key: "open",
    on: true,
    text: (
      <>
        The gallery stays open until <B>{formatDate(g.expires_at)}</B>
      </>
    ),
  });
  return out;
}

/**
 * What must be done before the link works (owner request 2026-12-11): publish, and a PIN when the gallery
 * opens with one. Both can be fixed right here instead of hunting for them in Gallery settings.
 */
function BeforeSharing({ gallery }: { gallery: S["GalleryOut"] }) {
  const update = useUpdateGallery(gallery.order_id);
  const [pin, setPin] = useState("");
  const needsPin = gallery.access_mode === "pin" && !gallery.pin_set;
  if (gallery.published && !needsPin) return null;

  async function save(body: Partial<S["GallerySettingsIn"]>, done: string) {
    try {
      await update.mutateAsync(body);
      toast.success(done);
      setPin("");
    } catch (e) {
      toast.error(
        e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : "Couldn't save.",
      );
    }
  }

  return (
    <section
      aria-label="Before you share"
      className="border-warning/25 bg-warning-subtle space-y-3 rounded-xl border p-4"
    >
      <p className="text-ink flex items-center gap-2 text-sm font-semibold">
        <TriangleAlert className="text-warning size-4 shrink-0" aria-hidden />
        Before you share, the link needs:
      </p>
      {needsPin ? (
        <div className="space-y-1.5">
          <Label htmlFor="share-pin">A 6-digit PIN</Label>
          <div className="flex gap-2">
            <Input
              id="share-pin"
              inputMode="numeric"
              value={pin}
              onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
              maxLength={6}
              placeholder="e.g. 482915"
              className="bg-surface"
            />
            <Button
              variant="outline"
              className="bg-surface"
              disabled={pin.length !== 6 || update.isPending}
              onClick={() => void save({ pin }, "PIN saved")}
            >
              Save PIN
            </Button>
          </div>
          <p className="text-ink-soft text-caption">Send the PIN separately from the link.</p>
        </div>
      ) : null}
      {!gallery.published ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-ink-soft text-sm">
            <B>Not published yet.</B> Until then the link shows a waiting page.
            {needsPin ? " Set the PIN first." : null}
          </p>
          <Button
            size="sm"
            variant="outline"
            className="bg-surface"
            disabled={needsPin || update.isPending}
            onClick={() => void save({ published: true }, "Gallery published")}
          >
            Publish now
          </Button>
        </div>
      ) : null}
    </section>
  );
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
            {recipientName ? (
              <>
                For <B>{recipientName}</B>, <B>{gallery.title}</B>.{" "}
              </>
            ) : (
              <>
                For <B>{gallery.title}</B>.{" "}
              </>
            )}
            Check what the link allows, then copy the message or send it on WhatsApp.
          </DialogDescription>
        </DialogHeader>
        <BeforeSharing gallery={gallery} />
        <section aria-label="What this link allows" className="border-line bg-surface rounded-lg border p-3">
          <ul className="space-y-1 text-sm">
            {rules(gallery, kind).map((r) => (
              <li key={r.key} className="flex items-start gap-2">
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
            <WhatsAppIcon data-icon="inline-start" aria-hidden />
            {phone ? "Send on WhatsApp" : "Open WhatsApp"}
          </a>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
