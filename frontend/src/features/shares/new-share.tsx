"use client";

import { FolderOpen, Link2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { DatePicker } from "@/components/shared/date-picker";
import { Field, FormActions } from "@/components/shared/form-layout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { formatBytes } from "@/features/media/drive-space";
import { uploads } from "@/features/media/uploads";
import { useBooking } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { toIsoDate } from "@/lib/format";

import { shareUploadKey, useCreateShare } from "./api";
import { LocalPicker } from "./local-picker";
import { plural, type LocalPhoto } from "./local-photos";

const DEFAULT_DAYS = 30;

function inDays(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return toIsoDate(d);
}

/**
 * Pick photos from this computer, set how the link opens, then upload only the ticked photos.
 * `orderId` ties the share to a booking (it shows there); its photos still stay out of the album.
 */
export function NewShare({ orderId }: { orderId?: string }) {
  const router = useRouter();
  const booking = useBooking(orderId ?? "", Boolean(orderId));
  const create = useCreateShare();
  const [photos, setPhotos] = useState<LocalPhoto[]>([]);
  const [title, setTitle] = useState("");
  const [expires, setExpires] = useState(inDays(DEFAULT_DAYS));
  const [pin, setPin] = useState("");
  const [message, setMessage] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const bytes = photos.reduce((sum, p) => sum + p.size, 0);
  const shownTitle = title || (booking.data ? booking.data.title : "");

  async function submit() {
    const found: Record<string, string> = {};
    if (!shownTitle.trim()) found.title = "Give the share a title.";
    if (!/^\d{4}-\d{2}-\d{2}$/.test(expires)) found.expires = "Choose the last day the link works.";
    if (pin && !/^\d{4,8}$/.test(pin)) found.pin = "Use 4 to 8 digits, or leave it empty.";
    if (!photos.length) found.photos = "Tick at least one photo.";
    setErrors(found);
    if (Object.keys(found).length) return;
    try {
      const share = await create.mutateAsync({
        title: shownTitle.trim(),
        order_id: orderId ?? null,
        expires_on: expires,
        pin: pin || null,
        message: message.trim() || null,
      });
      uploads.add(
        share.folder_id,
        shareUploadKey(share.id),
        photos.map((p) => p.picked),
      );
      toast.success(`Uploading ${plural(photos.length, "photo")}. The link is ready to send.`);
      router.push(`/shares/${share.id}`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't make the share.");
    }
  }

  const today = new Date();
  today.setHours(0, 0, 0, 0);

  return (
    <form
      className="space-y-section"
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
    >
      <Section
        icon={FolderOpen}
        title="Photos"
        description="Open a folder on this computer and tick the photos to send. Only those upload, as web-size copies; your originals stay where they are."
      >
        <Panel>
          <LocalPicker onChange={setPhotos} />
          {errors.photos ? (
            <p className="text-danger mt-3 text-sm" role="alert">
              {errors.photos}
            </p>
          ) : null}
        </Panel>
      </Section>

      <Section icon={Link2} title="Link" description="How the link opens, and for how long.">
        <Panel className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Title" htmlFor="share-title" required error={errors.title} hint="Shown at the top of the page.">
              <Input
                id="share-title"
                value={shownTitle}
                maxLength={120}
                placeholder="e.g. Sangeet highlights"
                onChange={(e) => setTitle(e.target.value)}
              />
            </Field>
            <Field label="Link works until" htmlFor="share-expires" required error={errors.expires} hint="The photos are deleted from our servers after this day.">
              <DatePicker id="share-expires" value={expires} onChange={setExpires} fromDate={today} invalid={Boolean(errors.expires)} />
            </Field>
            <Field label="PIN" htmlFor="share-pin" error={errors.pin} hint="Optional. 4 to 8 digits; send it separately.">
              <Input
                id="share-pin"
                value={pin}
                inputMode="numeric"
                autoComplete="off"
                maxLength={8}
                placeholder="No PIN"
                onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
              />
            </Field>
          </div>
          <Field label="Message" htmlFor="share-message" hint="Optional. Shown above the photos.">
            <Textarea
              id="share-message"
              value={message}
              maxLength={500}
              rows={2}
              onChange={(e) => setMessage(e.target.value)}
            />
          </Field>
        </Panel>
      </Section>

      <FormActions>
        <p className="text-ink-soft mr-auto text-sm tabular-nums">
          {photos.length ? `${plural(photos.length, "photo")} · ${formatBytes(bytes)}` : "No photos ticked yet"}
        </p>
        <Button type="submit" disabled={create.isPending}>
          {photos.length ? `Upload ${plural(photos.length, "photo")} and make the link` : "Make the link"}
        </Button>
      </FormActions>
    </form>
  );
}
