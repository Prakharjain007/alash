"use client";

import {
  ExternalLink,
  File as FileIcon,
  FileArchive,
  FileImage,
  FilePlus,
  FileText,
  FileVideo,
  ImagePlus,
  Images,
  Settings2,
  Trash2,
  X,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { DatePicker } from "@/components/shared/date-picker";
import { Field, FormActions } from "@/components/shared/form-layout";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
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
import { formatBytes } from "@/features/media/drive-space";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";

import { useDeleteShare, useRemoveSharePhoto, useShare, useUpdateShare } from "./api";
import { LocalPicker } from "./local-picker";
import { lastDay, plural, type LocalPhoto } from "./local-photos";
import { ShareLinkCard } from "./share-link-card";
import { shareUploads, useShareUploads, type ShareUpload } from "./share-uploads";

const message = (e: unknown, fallback: string) => (e instanceof ApiError ? e.message : fallback);

export function ShareDetail({ id }: { id: string }) {
  const router = useRouter();
  const rows = useShareUploads(id);
  const busy = rows.some((u) => ["queued", "uploading", "offline"].includes(u.state));
  const share = useShare(id, busy);
  const { refetch } = share;
  const finished = rows.filter((u) => u.state === "done").length;
  useEffect(() => {
    if (finished) void refetch(); // a photo just finished: show it
  }, [finished, refetch]);
  const remove = useDeleteShare();
  const [confirm, setConfirm] = useState(false);
  const [adding, setAdding] = useState(false);
  const filePicker = useRef<HTMLInputElement>(null);

  if (share.isPending) return <RowsSkeleton rows={4} />;
  if (share.isError) return <ErrorState error={share.error} onRetry={() => share.refetch()} />;
  const s = share.data;
  const back = s.order_id
    ? { href: `/bookings/${s.order_id}?tab=photos`, label: s.order_title ?? "Booking" }
    : { href: "/shares", label: "Shares" };

  async function destroy() {
    try {
      await remove.mutateAsync(id);
      toast.success("Share deleted. The link no longer works.");
      router.push(back.href);
    } catch (e) {
      toast.error(message(e, "Couldn't delete the share."));
    }
  }

  return (
    <>
      <PageHeader
        back={back}
        title={s.title}
        description={
          s.order_title && s.order_id
            ? `Made from ${s.order_title}. Kept apart from its album and selection.`
            : "A share without a booking."
        }
        actions={
          <Button variant="outline" onClick={() => setConfirm(true)}>
            <Trash2 aria-hidden /> Delete share
          </Button>
        }
      />
      <div className="space-y-section">
        <ShareLinkCard share={s} />

        {rows.length ? <UploadProgress shareId={id} rows={rows} /> : null}

        <Section
          tone="peacock"
          icon={Images}
          title={`Photos and files (${s.photo_count})`}
          description={
            s.photo_count > s.ready_count
              ? `${plural(s.photo_count - s.ready_count, "item")} being prepared. They appear on the link as soon as they're ready.`
              : "Photos show as a gallery on the link. Other files (RAW, edits, video, documents) are offered as downloads from your Drive."
          }
          actions={
            <>
              {s.drive_folder_url ? (
                <a
                  href={s.drive_folder_url}
                  target="_blank"
                  rel="noreferrer"
                  className={buttonVariants({ variant: "ghost" })}
                >
                  <ExternalLink aria-hidden /> Originals in Drive
                </a>
              ) : null}
              {s.expired ? null : (
                <>
                  <Button variant="outline" onClick={() => filePicker.current?.click()}>
                    <FilePlus aria-hidden /> Add files
                  </Button>
                  <Button variant="outline" onClick={() => setAdding(true)}>
                    <ImagePlus aria-hidden /> Add photos
                  </Button>
                  <input
                    ref={filePicker}
                    type="file"
                    multiple
                    hidden
                    aria-label="Files to share"
                    onChange={(e) => {
                      const files = Array.from(e.target.files ?? []);
                      e.target.value = "";
                      if (!files.length) return;
                      const n = shareUploads.add(
                        s.id,
                        files.map((file) => ({ file, source: null })),
                      );
                      toast.success(`Uploading ${plural(n, "file")}`, {
                        description: "Keep this tab open until they finish.",
                      });
                    }}
                  />
                </>
              )}
            </>
          }
        >
          <SharePhotos share={s} />
        </Section>

        {s.expired ? null : <LinkSettings share={s} />}
      </div>

      <AddPhotos share={s} open={adding} onClose={() => setAdding(false)} />

      <AlertDialog open={confirm} onOpenChange={setConfirm}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete {s.title}?</AlertDialogTitle>
            <AlertDialogDescription>
              The link stops working at once and its web copies are deleted. The originals stay in your Google
              Drive and on your computer.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep it</AlertDialogCancel>
            <AlertDialogAction
              className="bg-danger hover:bg-danger/90 text-white"
              onClick={() => void destroy()}
            >
              Delete share
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}

function UploadProgress({ shareId, rows }: { shareId: string; rows: ShareUpload[] }) {
  const total = rows.reduce((sum, r) => sum + r.size, 0);
  const loaded = rows.reduce((sum, r) => sum + (r.state === "done" ? r.size : r.loaded), 0);
  const percent = total ? Math.floor((loaded / total) * 100) : 0;
  const failed = rows.filter((r) => r.state === "failed");
  const left = rows.filter((r) => ["queued", "uploading", "offline"].includes(r.state)).length;
  const waiting = rows.filter((r) => r.state === "needs_file").length;
  return (
    <Panel className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <p className="text-ink min-w-0 flex-1 text-sm font-medium" role="status">
          {left
            ? `Uploading ${plural(left, "file")}: ${percent}%`
            : failed.length
              ? `${plural(failed.length, "file")} didn't upload`
              : waiting
                ? `${plural(waiting, "file")} left to upload: continue from the bar at the top`
                : `${plural(rows.length, "file")} uploaded`}
        </p>
        {!left && failed.length ? (
          <Button size="sm" variant="outline" onClick={() => shareUploads.retry(shareId)}>
            Try again
          </Button>
        ) : null}
        {!left ? (
          <Button size="sm" variant="ghost" onClick={() => shareUploads.dismiss(shareId)}>
            Hide
          </Button>
        ) : null}
      </div>
      <span className="bg-line block h-1.5 overflow-hidden rounded-full" aria-hidden>
        <span className="bg-oxblood block h-full" style={{ width: `${percent}%` }} />
      </span>
      {failed.length ? (
        <ul className="text-caption space-y-1">
          {failed.slice(0, 5).map((r) => (
            <li key={r.id} className="text-ink-soft">
              <span className="text-ink font-medium">{r.name}</span>: {r.error}
            </li>
          ))}
          {failed.length > 5 ? <li className="text-ink-muted">and {failed.length - 5} more</li> : null}
        </ul>
      ) : left ? (
        <p className="text-ink-soft text-caption">
          Originals go straight to your Google Drive. Keep this tab open; you can send the link now and
          everything appears on it as it finishes.
        </p>
      ) : null}
    </Panel>
  );
}

function fileIcon(type: string | null | undefined) {
  if (!type) return FileIcon;
  if (type.startsWith("image/")) return FileImage;
  if (type.startsWith("video/")) return FileVideo;
  if (/zip|rar|7z|tar|compressed/.test(type)) return FileArchive;
  if (type.startsWith("text/") || /pdf|word|document|sheet|presentation/.test(type)) return FileText;
  return FileIcon;
}

function SharePhotos({ share }: { share: S["PhotoShareDetail"] }) {
  const remove = useRemoveSharePhoto(share.id);
  const photos = share.photos.filter((p) => p.kind !== "file");
  const files = share.photos.filter((p) => p.kind === "file");
  const drop = (p: S["SharePhotoOut"]) =>
    remove.mutate(p.id, { onError: (e) => toast.error(message(e, "Couldn't remove it.")) });
  if (share.photos.length === 0) {
    return (
      <EmptyState
        tone="peacock"
        icon={Images}
        title={share.expired ? "This share has ended" : "Nothing shared yet"}
        body={
          share.expired
            ? "Its web copies were deleted when the link ended."
            : "Add photos for a gallery, or any files (RAW, edits, video, documents) as downloads."
        }
      />
    );
  }
  return (
    <div className="space-y-4">
      {files.length ? (
        <Panel flush>
          <ul aria-label="Shared files" className="divide-line divide-y">
            {files.map((f) => {
              const Icon = fileIcon(f.content_type);
              return (
                <li key={f.id} className="flex items-center gap-3 py-3 pr-3 pl-5">
                  <span className="bg-peacock-subtle text-peacock grid size-9 shrink-0 place-items-center rounded-lg">
                    <Icon aria-hidden className="size-4" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="text-ink block truncate text-sm font-medium">{f.filename}</span>
                    <span className="text-ink-muted text-caption tabular-nums">
                      {formatBytes(f.size_bytes)}
                      {f.status === "ready" ? " · Download on the link" : " · Uploading…"}
                    </span>
                  </span>
                  <Button
                    size="icon-sm"
                    variant="ghost"
                    aria-label={`Remove ${f.filename}`}
                    disabled={remove.isPending}
                    onClick={() => drop(f)}
                  >
                    <X aria-hidden />
                  </Button>
                </li>
              );
            })}
          </ul>
        </Panel>
      ) : null}
      {photos.length ? <PhotoGrid photos={photos} busy={remove.isPending} onRemove={drop} /> : null}
    </div>
  );
}

function PhotoGrid({
  photos,
  busy,
  onRemove,
}: {
  photos: S["SharePhotoOut"][];
  busy: boolean;
  onRemove: (p: S["SharePhotoOut"]) => void;
}) {
  return (
    <Panel>
      <ul aria-label="Shared photos" className="grid grid-cols-3 gap-2 sm:grid-cols-5 lg:grid-cols-7">
        {photos.map((p) => (
          <li key={p.id} className="group relative">
            <span className="bg-surface-sunken border-line block aspect-square overflow-hidden rounded-lg border">
              {p.thumb_url ? (
                // eslint-disable-next-line @next/next/no-img-element -- signed, already-sized thumbnail
                <img src={p.thumb_url} alt="" loading="lazy" className="size-full object-cover" />
              ) : (
                <span className="text-ink-muted text-caption grid size-full place-items-center px-1 text-center">
                  {p.status === "failed" ? "Couldn't read" : "Preparing…"}
                </span>
              )}
            </span>
            <span className="text-ink-soft text-caption mt-1 block truncate">{p.filename}</span>
            <button
              type="button"
              aria-label={`Remove ${p.filename}`}
              disabled={busy}
              onClick={() => onRemove(p)}
              className="bg-surface/95 text-ink hover:text-danger border-line focus-visible:ring-ring/50 absolute top-1.5 right-1.5 grid size-7 place-items-center rounded-full border opacity-100 outline-none focus-visible:ring-3 sm:opacity-0 sm:group-hover:opacity-100 sm:focus-visible:opacity-100"
            >
              <X aria-hidden className="size-3.5" />
            </button>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function AddPhotos({
  share,
  open,
  onClose,
}: {
  share: S["PhotoShareDetail"];
  open: boolean;
  onClose: () => void;
}) {
  const [photos, setPhotos] = useState<LocalPhoto[]>([]);
  function add() {
    const queued = shareUploads.add(
      share.id,
      photos.map((p) => p.picked),
    );
    toast.success(`Uploading ${plural(queued, "photo")}. Ones already on the share are skipped.`);
    setPhotos([]);
    onClose();
  }
  return (
    <Dialog open={open} onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-5xl">
        <DialogHeader>
          <DialogTitle>Add photos to {share.title}</DialogTitle>
          <DialogDescription>Tick photos on this computer. Only those upload.</DialogDescription>
        </DialogHeader>
        {open ? <LocalPicker onChange={setPhotos} /> : null}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button disabled={!photos.length} onClick={add}>
            {photos.length ? `Upload ${plural(photos.length, "photo")}` : "Upload"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function LinkSettings({ share }: { share: S["PhotoShareDetail"] }) {
  const update = useUpdateShare(share.id);
  const [expires, setExpires] = useState(lastDay(share.expires_at));
  const [pin, setPin] = useState("");
  const [error, setError] = useState<string>();
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  async function save(body: Parameters<typeof update.mutateAsync>[0], done: string) {
    try {
      await update.mutateAsync(body);
      setPin("");
      setError(undefined);
      toast.success(done);
    } catch (e) {
      setError(message(e, "Couldn't save."));
    }
  }

  return (
    <Section tone="peacock" icon={Settings2} title="Link settings">
      <Panel>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (pin && !/^\d{4,8}$/.test(pin)) return setError("Use 4 to 8 digits for the PIN.");
            void save(
              { expires_on: expires, ...(pin ? { pin } : {}) },
              pin ? "Saved. The link now needs the new PIN." : "Saved.",
            );
          }}
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Link works until" htmlFor="edit-expires" error={error}>
              <DatePicker id="edit-expires" value={expires} onChange={setExpires} fromDate={today} />
            </Field>
            <Field
              label={share.has_pin ? "New PIN" : "PIN"}
              htmlFor="edit-pin"
              hint={share.has_pin ? "Leave empty to keep the current PIN." : "Optional. 4 to 8 digits."}
            >
              <Input
                id="edit-pin"
                value={pin}
                inputMode="numeric"
                autoComplete="off"
                maxLength={8}
                onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
              />
            </Field>
          </div>
          <FormActions>
            {share.has_pin ? (
              <Button
                type="button"
                variant="ghost"
                state={update.status}
                disabled={update.isPending}
                onClick={() =>
                  void save({ remove_pin: true }, "PIN removed. Anyone with the link can open it.")
                }
              >
                Remove PIN
              </Button>
            ) : null}
            <Button type="submit" variant="outline" state={update.status} disabled={update.isPending}>
              Save settings
            </Button>
          </FormActions>
        </form>
      </Panel>
    </Section>
  );
}
