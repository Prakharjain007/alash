"use client";

import { File as FileIcon, FilePlus, FolderOpen, HardDrive, Link2, X } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { DatePicker } from "@/components/shared/date-picker";
import { Field, FormActions } from "@/components/shared/form-layout";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { formatBytes } from "@/features/media/drive-space";
import { useDriveStatus } from "@/features/media/api";
import { useBooking } from "@/features/studio-data";
import { showError } from "@/lib/notify";
import { toIsoDate } from "@/lib/format";

import { useCreateShare } from "./api";
import { LocalPicker } from "./local-picker";
import { plural, type LocalPhoto } from "./local-photos";
import { shareUploads } from "./share-uploads";

const DEFAULT_DAYS = 30;

function inDays(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return toIsoDate(d);
}

/**
 * Pick photos (a gallery on the link) and any other files (RAW, edits, video, documents: downloads)
 * from this computer, set how the link opens, then upload only those. Shares stand apart from
 * albums, selection and guest face search. `orderId` ties the share to a booking (it shows there);
 * its contents still stay out of the album.
 */
export function NewShare({ orderId }: { orderId?: string }) {
  const router = useRouter();
  const booking = useBooking(orderId ?? "", Boolean(orderId));
  const create = useCreateShare();
  const drive = useDriveStatus();
  const noDrive = drive.data ? !drive.data.connected : false;
  const [photos, setPhotos] = useState<LocalPhoto[]>([]);
  const [files, setFiles] = useState<File[]>([]);
  const filePicker = useRef<HTMLInputElement>(null);
  const [title, setTitle] = useState("");
  const [expires, setExpires] = useState(inDays(DEFAULT_DAYS));
  const [pin, setPin] = useState("");
  const [message, setMessage] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const bytes = photos.reduce((sum, p) => sum + p.size, 0) + files.reduce((sum, f) => sum + f.size, 0);
  const count = photos.length + files.length;
  const what = files.length ? plural(count, "item") : plural(photos.length, "photo");
  const shownTitle = title || (booking.data ? booking.data.title : "");

  async function submit() {
    const found: Record<string, string> = {};
    if (!shownTitle.trim()) found.title = "Give the share a title.";
    if (!/^\d{4}-\d{2}-\d{2}$/.test(expires)) found.expires = "Choose the last day the link works.";
    if (pin && !/^\d{4,8}$/.test(pin)) found.pin = "Use 4 to 8 digits, or leave it empty.";
    if (!count) found.photos = "Tick at least one photo or add a file.";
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
      shareUploads.add(share.id, [
        ...photos.map((p) => p.picked),
        ...files.map((file) => ({ file, source: null })),
      ]);
      toast.success(`Uploading ${what}. The link is ready to send.`);
      router.push(`/shares/${share.id}`);
    } catch (e) {
      showError(e, "Couldn't make the share.");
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
        look="band"
        tone="peacock"
        icon={FolderOpen}
        title="Photos"
        description="Open a folder on this computer and tick the photos to send. Only those upload: each original goes straight to your Google Drive (Shares folder), and the link shows web-size copies."
      >
        {noDrive ? <ConnectDrive /> : null}
        <Panel>
          <LocalPicker onChange={setPhotos} />
          {errors.photos ? (
            <p className="text-danger mt-3 text-sm" role="alert">
              {errors.photos}
            </p>
          ) : null}
        </Panel>
      </Section>

      <Section
        look="ruled"
        tone="peacock"
        icon={FileIcon}
        title="Other files"
        description="Optional. Any file: RAW, edited exports, PSDs, video, PDFs or ZIPs, up to 5 GB each. They go only to your Google Drive, and the link offers them as downloads."
        actions={
          <Button type="button" variant="outline" onClick={() => filePicker.current?.click()}>
            <FilePlus aria-hidden /> Add files
          </Button>
        }
      >
        <input
          ref={filePicker}
          type="file"
          multiple
          hidden
          aria-label="Files to share"
          onChange={(e) => {
            const picked = Array.from(e.target.files ?? []);
            e.target.value = "";
            setFiles((have) => [
              ...have,
              ...picked.filter((f) => !have.some((h) => h.name === f.name && h.size === f.size)),
            ]);
          }}
        />
        {files.length ? (
          <Panel flush>
            <ul aria-label="Files to share" className="divide-line divide-y">
              {files.map((f) => (
                <li key={`${f.name}-${f.size}`} className="flex items-center gap-3 py-2.5 pr-3 pl-5">
                  <FileIcon aria-hidden className="text-peacock size-4 shrink-0" />
                  <span className="text-ink min-w-0 flex-1 truncate text-sm">{f.name}</span>
                  <span className="text-ink-muted text-caption shrink-0 tabular-nums">
                    {formatBytes(f.size)}
                  </span>
                  <Button
                    type="button"
                    size="icon-sm"
                    variant="ghost"
                    aria-label={`Remove ${f.name}`}
                    onClick={() => setFiles((have) => have.filter((h) => h !== f))}
                  >
                    <X aria-hidden />
                  </Button>
                </li>
              ))}
            </ul>
          </Panel>
        ) : null}
      </Section>

      <Section
        look="ruled"
        tone="peacock"
        icon={Link2}
        title="Link"
        description="How the link opens, and for how long."
      >
        <Panel className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label="Title"
              htmlFor="share-title"
              required
              error={errors.title}
              hint="Shown at the top of the page."
            >
              <Input
                id="share-title"
                value={shownTitle}
                maxLength={120}
                placeholder="e.g. Sangeet highlights"
                onChange={(e) => setTitle(e.target.value)}
              />
            </Field>
            <Field
              label="Link works until"
              htmlFor="share-expires"
              required
              error={errors.expires}
              hint="The link stops and its web copies are deleted after this day. Originals stay in your Drive."
            >
              <DatePicker
                id="share-expires"
                value={expires}
                onChange={setExpires}
                fromDate={today}
                invalid={Boolean(errors.expires)}
              />
            </Field>
            <Field
              label="PIN"
              htmlFor="share-pin"
              error={errors.pin}
              hint="Optional. 4 to 8 digits; send it separately."
            >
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
          <Field label="Message" htmlFor="share-message" hint="Optional. Shown at the top of the link.">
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
          {count ? `${what} · ${formatBytes(bytes)}` : "Nothing picked yet"}
        </p>
        <Button type="submit" state={create.status} disabled={create.isPending || noDrive}>
          {count ? `Upload ${what} and make the link` : "Make the link"}
        </Button>
      </FormActions>
    </form>
  );
}

/** Shares keep their originals in the studio's Drive, so one must be connected first. */
function ConnectDrive() {
  return (
    <div
      role="status"
      className="border-warning/15 bg-warning-subtle text-ink flex flex-wrap items-center gap-3 rounded-2xl border p-4 text-sm"
    >
      <HardDrive aria-hidden className="text-warning size-5 shrink-0" />
      <p className="min-w-0 flex-1">
        <span className="font-medium">Connect Google Drive first.</span> A share saves its originals and files
        in your Drive; Studio Slate keeps only the web-size photo copies the link shows.
      </p>
      <Link href="/settings/drive" className={buttonVariants({ variant: "outline", size: "sm" })}>
        Connect Google Drive
      </Link>
    </div>
  );
}
