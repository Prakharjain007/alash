"use client";

import { useQueryClient } from "@tanstack/react-query";
import { CloudUpload, FolderOpen, FolderPlus, RotateCcw, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useCan } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

import { mediaKeys, putWithProgress, useDriveStatus, useFolders, usePhotos } from "./api";
import { DriveChooser } from "./drive-chooser";
import { DriveImportButton } from "./drive-picker";
import { filesFromDrop, PHOTO_ACCEPT, photosOnly } from "./folder-files";

type Item = {
  key: string;
  file: File;
  progress: number;
  state: "queued" | "uploading" | "done" | "failed";
  error?: string;
};
const CONCURRENCY = 3;

function Uploader({ folderId, onDone }: { folderId: string; onDone: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);
  const [items, setItems] = useState<Item[]>([]);
  const [dragging, setDragging] = useState(false);
  const update = (key: string, patch: Partial<Item>) =>
    setItems((list) => list.map((i) => (i.key === key ? { ...i, ...patch } : i)));

  async function uploadOne(item: Item) {
    update(item.key, { state: "uploading", progress: 0, error: undefined });
    try {
      const batch = await call(
        api.POST("/api/v1/media/folders/{folder_id}/uploads", {
          params: { path: { folder_id: folderId } },
          body: {
            files: [
              {
                filename: item.file.name,
                size_bytes: item.file.size,
                content_type: item.file.type || "application/octet-stream",
              },
            ],
          },
        }),
      );
      if (batch.rejected.length) throw new Error(batch.rejected[0]);
      const ticket = batch.tickets[0];
      await putWithProgress(ticket.upload_url, item.file, ticket.headers, (p) =>
        update(item.key, { progress: p }),
      );
      await call(
        api.POST("/api/v1/media/photos/{photo_id}/complete", {
          params: { path: { photo_id: ticket.photo_id } },
        }),
      );
      update(item.key, { state: "done", progress: 1 });
    } catch (e) {
      update(item.key, {
        state: "failed",
        error: e instanceof ApiError ? e.message : e instanceof Error ? e.message : "Upload failed",
      });
    }
  }

  async function run(queue: Item[]) {
    const pending = [...queue];
    const workers = Array.from({ length: CONCURRENCY }, async () => {
      for (let next = pending.shift(); next; next = pending.shift()) await uploadOne(next);
    });
    await Promise.all(workers);
    onDone();
  }

  function add(files: Iterable<File>, fromFolder = false) {
    const { photos, skipped } = photosOnly(files);
    if (skipped > 0)
      toast.info(
        `${skipped} ${skipped === 1 ? "file isn't a photo" : "files aren't photos"} and ${skipped === 1 ? "was" : "were"} skipped.`,
      );
    if (photos.length === 0) {
      if (fromFolder) toast.error("That folder has no JPEG or RAW photos.");
      return;
    }
    const fresh = photos.map((file, i) => ({
      key: `${Date.now()}-${i}-${file.name}`,
      file,
      progress: 0,
      state: "queued" as const,
    }));
    setItems((list) => [...list, ...fresh]);
    void run(fresh);
  }

  const failed = items.filter((i) => i.state === "failed");
  const done = items.filter((i) => i.state === "done").length;
  return (
    <div className="space-y-3">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          void filesFromDrop(e.dataTransfer).then((files) => add(files, true));
        }}
        className={cn(
          "border-line-strong bg-surface flex flex-col items-center gap-2 rounded-lg border border-dashed px-6 py-8 text-center transition-colors",
          dragging && "border-oxblood bg-surface-sunken",
        )}
      >
        <CloudUpload className="text-ink-soft size-6" aria-hidden />
        <p className="text-ink text-sm font-medium">Drop photos or a whole folder here</p>
        <p className="text-ink-muted text-caption">
          JPEG or RAW. Folders are read with their sub-folders. Originals are saved to Google Drive; the
          gallery gets web copies.
        </p>
        <input
          ref={input}
          type="file"
          multiple
          className="sr-only"
          id={`files-${folderId}`}
          accept={PHOTO_ACCEPT}
          onChange={(e) => {
            if (e.target.files) add(e.target.files);
            e.target.value = "";
          }}
        />
        <input
          ref={(el) => {
            folderInput.current = el;
            // Folder picking isn't in React's typings; set the standard attribute directly.
            el?.setAttribute("webkitdirectory", "");
          }}
          type="file"
          multiple
          className="sr-only"
          id={`folder-${folderId}`}
          aria-label="Choose a folder of photos"
          tabIndex={-1}
          onChange={(e) => {
            if (e.target.files) add(e.target.files, true);
            e.target.value = "";
          }}
        />
        <div className="flex flex-wrap justify-center gap-2">
          <Button type="button" variant="outline" onClick={() => input.current?.click()}>
            Choose files
          </Button>
          <Button type="button" variant="outline" onClick={() => folderInput.current?.click()}>
            <FolderOpen data-icon="inline-start" aria-hidden />
            Choose a folder
          </Button>
        </div>
      </div>
      {items.length > 0 ? (
        <div className="space-y-2 text-sm" aria-live="polite">
          <p className="text-ink">
            {done} of {items.length} uploaded{failed.length ? `, ${failed.length} failed` : ""}
          </p>
          {failed.length ? (
            <Button type="button" size="sm" variant="outline" onClick={() => void run(failed)}>
              <RotateCcw className="size-3.5" aria-hidden /> Retry failed uploads
            </Button>
          ) : null}
          <ul className="max-h-40 space-y-1 overflow-y-auto">
            {items
              .filter((i) => i.state !== "done")
              .map((i) => (
                <li key={i.key} className="flex items-center gap-2">
                  <span className="text-ink-soft w-48 truncate">{i.file.name}</span>
                  <span className="bg-line h-1.5 flex-1 overflow-hidden rounded-full">
                    <span
                      className={cn("block h-full", i.state === "failed" ? "bg-danger" : "bg-oxblood")}
                      style={{ width: `${Math.round(i.progress * 100)}%` }}
                    />
                  </span>
                  {i.error ? <span className="text-danger w-56 truncate">{i.error}</span> : null}
                </li>
              ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}

const DRIVE_LABEL: Record<S["DriveSync"], string> = {
  pending: "Saving to Drive",
  waiting: "Waiting for Drive",
  done: "In Drive",
  failed: "Drive upload failed",
  not_connected: "Drive not connected",
};

function PhotoGrid({ folderId }: { folderId: string }) {
  const can = useCan();
  const qc = useQueryClient();
  const photos = usePhotos(folderId);
  async function remove(p: S["PhotoOut"]) {
    try {
      await call(api.DELETE("/api/v1/media/photos/{photo_id}", { params: { path: { photo_id: p.id } } }));
      await qc.invalidateQueries({ queryKey: mediaKeys.photos(folderId) });
      toast.success("Photo removed from the gallery. The original in Drive is kept.");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't remove the photo.");
    }
  }
  if (photos.isPending) return <RowsSkeleton rows={2} />;
  if (photos.isError) return <ErrorState error={photos.error} onRetry={() => photos.refetch()} />;
  if (photos.data.items.length === 0)
    return (
      <EmptyState
        title="No photos in this folder yet"
        body="Upload from your computer or import from Google Drive."
      />
    );
  const count = photos.data.items.length;
  return (
    <div className="space-y-2">
      <p className="text-ink-soft text-sm">
        {count} {count === 1 ? "photo" : "photos"} in this folder
      </p>
      {/* The grid scrolls in place, so a large folder doesn't push the rest of the page down. */}
      <div
        role="region"
        aria-label="Photos in this folder"
        tabIndex={0}
        className="border-line bg-paper max-h-144 [scrollbar-gutter:stable] overflow-y-auto overscroll-contain rounded-xl border p-2"
      >
        <ul className="grid grid-cols-3 gap-2 sm:grid-cols-5 lg:grid-cols-6">
          {photos.data.items.map((p) => (
            <li
              key={p.id}
              className="group bg-surface-sunken relative aspect-square overflow-hidden rounded-md"
            >
              {p.thumb_url ? (
                // eslint-disable-next-line @next/next/no-img-element -- signed, short-lived storage URL
                <img
                  decoding="async"
                  src={p.thumb_url}
                  alt={p.original_filename}
                  loading="lazy"
                  className="size-full object-cover"
                />
              ) : (
                <span className="text-ink-soft text-caption flex size-full items-center justify-center p-2 text-center">
                  {p.is_raw ? `RAW: ${p.original_filename}` : p.status === "failed" ? p.error : "Processing…"}
                </span>
              )}
              <span
                className={cn(
                  "text-caption absolute bottom-1 left-1 rounded-sm bg-black/60 px-1 text-white",
                  p.drive_status === "done" && "bg-success/85",
                )}
              >
                {DRIVE_LABEL[p.drive_status]}
              </span>
              {can("media.manage") ? (
                <button
                  type="button"
                  aria-label={`Remove ${p.original_filename}`}
                  onClick={() => remove(p)}
                  className="absolute top-1 right-1 hidden rounded-md bg-black/60 p-1.5 text-white group-hover:block focus-visible:block"
                >
                  <Trash2 className="size-3.5" />
                </button>
              ) : null}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

/** Photos of a booking: folders per function, uploads, Drive status. */
export function PhotosPanel({ orderId }: { orderId: string }) {
  const can = useCan();
  const qc = useQueryClient();
  const folders = useFolders(orderId);
  const drive = useDriveStatus();
  const [active, setActive] = useState<string | null>(null);
  const [newFolder, setNewFolder] = useState("");
  if (folders.isPending) return <RowsSkeleton rows={2} />;
  if (folders.isError) return <ErrorState error={folders.error} onRetry={() => folders.refetch()} />;
  const current = active ?? folders.data[0]?.id ?? null;

  async function addFolder() {
    if (!newFolder.trim()) return;
    try {
      await call(
        api.POST("/api/v1/media/orders/{order_id}/folders", {
          params: { path: { order_id: orderId } },
          body: { name: newFolder.trim() },
        }),
      );
      setNewFolder("");
      await qc.invalidateQueries({ queryKey: mediaKeys.folders(orderId) });
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't add the folder.");
    }
  }
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: mediaKeys.folders(orderId) });
    if (current) void qc.invalidateQueries({ queryKey: mediaKeys.photos(current) });
  };

  return (
    <div className="space-y-4">
      {drive.data && !drive.data.connected ? (
        <div
          role="status"
          className="border-warning/30 bg-warning-subtle text-ink rounded-lg border px-4 py-3 text-sm"
        >
          Originals are kept until Google Drive is connected, then saved there automatically.{" "}
          {can("media.manage") ? (
            <Link href="/settings/drive" className="font-medium underline underline-offset-4">
              Connect Google Drive
            </Link>
          ) : null}
        </div>
      ) : null}
      <DriveChooser
        orderId={orderId}
        folder={folders.data.find((f) => f.id === current) ?? null}
        canManage={can("media.manage")}
      />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" aria-label="Folders" className="flex flex-wrap gap-1.5">
          {folders.data.map((f) => (
            <button
              key={f.id}
              role="tab"
              type="button"
              aria-selected={f.id === current}
              onClick={() => setActive(f.id)}
              className={cn(
                "inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-sm transition-colors",
                f.id === current
                  ? "border-oxblood bg-oxblood text-paper"
                  : "border-line bg-surface text-ink hover:border-line-strong",
              )}
            >
              {f.name}
              <span className={cn("tabular-nums", f.id === current ? "text-paper/70" : "text-ink-muted")}>
                {f.photo_count}
              </span>
            </button>
          ))}
        </div>
        {can("media.manage") ? (
          <span className="flex items-center gap-1">
            <Input
              aria-label="New folder name"
              placeholder="e.g. Haldi"
              value={newFolder}
              className="w-40"
              onChange={(e) => setNewFolder(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && void addFolder()}
            />
            <Button type="button" size="icon" variant="outline" aria-label="Add folder" onClick={addFolder}>
              <FolderPlus className="size-4" />
            </Button>
          </span>
        ) : null}
      </div>
      {folders.data.length === 0 ? (
        <EmptyState title="No folders yet" body="Add a folder to start uploading photos." />
      ) : null}
      {current ? (
        <Panel className="space-y-5">
          {drive.data?.connected ? (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Badge variant="success">Google Drive connected</Badge>
              <DriveImportButton folderId={current} onQueued={refresh} />
            </div>
          ) : null}
          <Uploader folderId={current} onDone={refresh} />
          <PhotoGrid folderId={current} />
        </Panel>
      ) : null}
    </div>
  );
}
