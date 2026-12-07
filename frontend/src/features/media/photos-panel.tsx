"use client";

import { useQueryClient } from "@tanstack/react-query";
import { CloudUpload, FolderOpen, FolderPlus, RotateCcw, Trash2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useCan } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

import { mediaKeys, useDriveSpace, useDriveStatus, useFolderSummary, useFolders } from "./api";
import { DriveSpaceLine, NoRoomDialog, wontFit } from "./drive-space";
import { DriveChooser } from "./drive-chooser";
import { DriveImportButton } from "./drive-picker";
import { filesFromDrop, isPhotoFile, PHOTO_ACCEPT } from "./folder-files";
import { uploads, useUploads } from "./uploads";
import {
  canReopenFiles,
  chooseUploadDirectory,
  dropHandles,
  fingerprint,
  pickFiles,
  pickFolder,
  readUploadDirectory,
  withoutSource,
  type DirHandle,
  type Picked,
} from "./uploads/sources";

const subscribeToFilePickerSupport = () => () => {};
const ACTIVE_STATES = new Set(["queued", "uploading", "offline"]);

/**
 * Drop zone and pickers for one folder. The files go to the tab-wide upload queue, so they keep
 * uploading if the studio leaves this page, and resume after a lost connection or a reload.
 */
function Uploader({
  folderId,
  orderId,
  folderName,
  space,
  onDone,
}: {
  folderId: string;
  orderId: string;
  folderName: string;
  space: S["DriveSpaceOut"] | undefined;
  onDone: () => void;
}) {
  const [noRoom, setNoRoom] = useState<Picked[] | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [watch, setWatch] = useState<DirHandle | null>(null);
  const [watchError, setWatchError] = useState("");
  const canWatch = useSyncExternalStore(subscribeToFilePickerSupport, canReopenFiles, () => false);
  const spaceRef = useRef(space);
  useEffect(() => {
    spaceRef.current = space;
  }, [space]);

  useEffect(() => {
    if (!watch) return;
    let stopped = false;
    let timer: number;
    let previous = new Map<string, string>();
    const queued = new Map<string, string>();
    async function scan(directory: DirHandle) {
      try {
        const observed = await readUploadDirectory(directory);
        if (stopped) return;
        const current = new Map<string, string>();
        const fresh = observed.filter(({ file, source }) => {
          const key = source?.kind === "dir" ? JSON.stringify(source.path) : file.name;
          const stamp = fingerprint(file);
          current.set(key, stamp);
          return file.size > 0 && previous.get(key) === stamp && queued.get(key) !== stamp;
        });
        previous = current;
        if (fresh.length > 0) {
          if (
            wontFit(
              spaceRef.current,
              fresh.reduce((bytes, item) => bytes + item.file.size, 0),
            )
          ) {
            setWatchError("Google Drive is low on space. Free some space to resume.");
          } else {
            uploads.add(folderId, orderId, fresh);
            for (const { file, source } of fresh) {
              const key = source?.kind === "dir" ? JSON.stringify(source.path) : file.name;
              queued.set(key, fingerprint(file));
            }
            setWatchError("");
          }
        } else {
          setWatchError("");
        }
      } catch {
        if (!stopped)
          setWatchError("Cannot read the watched folder. Reconnect the drive or choose the folder again.");
      } finally {
        if (!stopped) timer = window.setTimeout(() => void scan(directory), 5000);
      }
    }
    void scan(watch);
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [folderId, orderId, watch]);
  const items = useUploads().filter((u) => u.folderId === folderId);
  const done = items.filter((i) => i.state === "done").length;
  const failed = items.filter((i) => i.state === "failed");
  const active = items.filter((i) => ACTIVE_STATES.has(i.state)).length;
  const offline = items.filter((i) => i.state === "offline").length;
  const waiting = items.filter((i) => i.state === "needs_file").length;

  // New photos appear in the grid as each one finishes.
  const finished = useRef(done);
  useEffect(() => {
    if (done > finished.current) onDone();
    finished.current = done;
  }, [done, onDone]);

  function add(picked: Picked[], fromFolder = false) {
    const photos = picked.filter((p) => isPhotoFile(p.file));
    const skipped = picked.length - photos.length;
    if (skipped > 0)
      toast.info(
        `${skipped} ${skipped === 1 ? "file isn't a photo" : "files aren't photos"} and ${skipped === 1 ? "was" : "were"} skipped.`,
      );
    if (photos.length === 0) {
      if (fromFolder) toast.error("That folder has no JPEG or RAW photos.");
      return;
    }
    photos.sort((a, b) => a.file.name.localeCompare(b.file.name, "en", { numeric: true }));
    // Say so before the upload starts if the folder's Google Drive can't take these originals.
    if (
      wontFit(
        space,
        photos.reduce((sum, p) => sum + p.file.size, 0),
      )
    ) {
      setNoRoom(photos);
      return;
    }
    queue(photos);
  }

  function queue(photos: Picked[]) {
    const { alreadyDone } = uploads.add(folderId, orderId, photos);
    if (alreadyDone > 0)
      toast.info(
        `${alreadyDone} ${alreadyDone === 1 ? "photo was" : "photos were"} already uploaded here and skipped.`,
      );
  }

  // Chrome and Edge give file handles, so an interrupted upload can reopen its files after a reload.
  async function choose(kind: "files" | "folder") {
    const picked = kind === "files" ? await pickFiles() : await pickFolder();
    if (picked === null) (kind === "files" ? input : folderInput).current?.click();
    else add(picked, kind === "folder");
  }

  return (
    <div className="space-y-3">
      <NoRoomDialog
        open={noRoom !== null}
        space={space}
        bytes={(noRoom ?? []).reduce((sum, p) => sum + p.file.size, 0)}
        count={noRoom?.length ?? 0}
        folder={{ id: folderId, name: folderName }}
        orderId={orderId}
        onUpload={() => {
          if (noRoom) queue(noRoom);
          setNoRoom(null);
        }}
        onCancel={() => setNoRoom(null)}
      />
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const handles = dropHandles(e.dataTransfer); // must be read before the event ends
          const picked = handles ?? filesFromDrop(e.dataTransfer).then(withoutSource);
          void picked.then((p) => add(p, true));
        }}
        className={cn(
          "border-line-strong bg-surface flex flex-col items-center gap-2 rounded-lg border border-dashed px-6 py-8 text-center transition-colors",
          dragging && "border-oxblood bg-surface-sunken",
        )}
      >
        <CloudUpload className="text-ink-soft size-6" aria-hidden />
        {/* Phones and tablets can't drop files or pick folders: they get their own wording. */}
        <p className="text-ink text-sm font-medium pointer-coarse:hidden">
          Drop photos or a whole folder here
        </p>
        <p className="text-ink hidden text-sm font-medium pointer-coarse:block">
          Add photos from your phone&apos;s gallery
        </p>
        <p className="text-ink-muted text-caption">
          JPEG or RAW.{" "}
          <span className="pointer-coarse:hidden">Folders are read with their sub-folders. </span>
          Originals are saved to Google Drive; the gallery gets web copies. Uploads carry on if the connection
          drops or you open another page.
        </p>
        <input
          ref={input}
          type="file"
          multiple
          className="sr-only"
          id={`files-${folderId}`}
          accept={PHOTO_ACCEPT}
          onChange={(e) => {
            if (e.target.files) add(withoutSource(e.target.files));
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
            if (e.target.files) add(withoutSource(e.target.files), true);
            e.target.value = "";
          }}
        />
        <div className="flex flex-wrap justify-center gap-2">
          <Button type="button" variant="outline" onClick={() => void choose("files")}>
            Choose files
          </Button>
          <Button
            type="button"
            variant="outline"
            className="pointer-coarse:hidden"
            onClick={() => void choose("folder")}
          >
            <FolderOpen data-icon="inline-start" aria-hidden />
            Choose a folder
          </Button>
        </div>
      </div>
      {canWatch ? (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={async () => {
              if (watch) {
                setWatch(null);
                setWatchError("");
              } else {
                const directory = await chooseUploadDirectory();
                if (directory) setWatch(directory);
              }
            }}
          >
            {watch ? "Stop watching" : "Watch a folder"}
          </Button>
          <p className="text-ink-muted text-caption" role="status">
            {watchError ||
              (watch
                ? `Watching ${watch.name}. Keep this Photos panel open.`
                : "Queue existing and new photos from a folder while this panel is open.")}
          </p>
        </div>
      ) : null}
      {items.length > 0 ? (
        <div className="space-y-2 text-sm" aria-live="polite">
          <ProgressRow
            label={
              offline > 0
                ? "Waiting for the internet connection"
                : active > 0
                  ? "Uploading"
                  : "Upload finished"
            }
            value={done}
            total={items.length}
            suffix="uploaded"
            note={
              [
                active > 0 ? `${number.format(items.length - done)} remaining` : "",
                failed.length ? `${number.format(failed.length)} failed` : "",
                waiting ? `${number.format(waiting)} need their files` : "",
              ]
                .filter(Boolean)
                .join(" · ") || undefined
            }
          />
          {failed.length || (active === 0 && done > 0) ? (
            <div className="flex flex-wrap items-center gap-2">
              {failed.length ? (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => uploads.retryFailed(folderId)}
                >
                  <RotateCcw className="size-3.5" aria-hidden /> Retry failed uploads
                </Button>
              ) : null}
              {active === 0 ? (
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => uploads.clearFinished(folderId)}
                >
                  Clear
                </Button>
              ) : null}
            </div>
          ) : null}
          {failed.length ? (
            <ul className="max-h-40 space-y-1 overflow-y-auto">
              {failed.map((i) => (
                <li key={i.id} className="flex items-center gap-2">
                  <span className="text-ink-soft min-w-0 flex-1 truncate">{i.name}</span>
                  <span className="text-danger min-w-0 flex-1 truncate">{i.error}</span>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

const number = new Intl.NumberFormat("en-IN");

/** One labelled bar: "Processed for the gallery  980 of 1,000". */
function ProgressRow({
  label,
  value,
  total,
  note,
  suffix,
}: {
  label: string;
  value: number;
  total: number;
  note?: string;
  suffix?: string;
}) {
  const percent = total ? Math.min(100, Math.floor((value / total) * 100)) : 0;
  const complete = total > 0 && value >= total;
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 text-sm">
        <span className="text-ink font-medium">{label}</span>
        <span className="text-ink-soft tabular-nums">
          {number.format(value)} of {number.format(total)}
          {suffix ? ` ${suffix}` : null}
          {note ? <span className="text-ink-muted"> · {note}</span> : null}
        </span>
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={value}
        className="bg-line h-2 overflow-hidden rounded-full"
      >
        <span
          className={cn("block h-full", complete ? "bg-success" : "bg-oxblood")}
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  );
}

/** A folder's photos as counts and progress bars. No thumbnails: the studio checks progress here. */
function FolderProgress({ folderId }: { folderId: string }) {
  const can = useCan();
  const qc = useQueryClient();
  const summary = useFolderSummary(folderId);
  async function remove(id: string) {
    try {
      await call(api.DELETE("/api/v1/media/photos/{photo_id}", { params: { path: { photo_id: id } } }));
      await qc.invalidateQueries({ queryKey: mediaKeys.summary(folderId) });
      toast.success("Photo removed.");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't remove the photo.");
    }
  }
  if (summary.isPending) return <RowsSkeleton rows={2} />;
  if (summary.isError) return <ErrorState error={summary.error} onRetry={() => summary.refetch()} />;
  const s = summary.data;
  if (s.total === 0)
    return (
      <EmptyState
        tone="peacock"
        title="No photos in this folder yet"
        body="Upload from your computer or import from Google Drive."
      />
    );
  const driveNote = [
    s.drive_waiting ? `${number.format(s.drive_waiting)} waiting` : "",
    s.drive_failed ? `${number.format(s.drive_failed)} failed` : "",
    s.drive_not_connected ? "Drive not connected" : "",
  ]
    .filter(Boolean)
    .join(" · ");
  return (
    <div className="border-line bg-paper space-y-4 rounded-xl border p-4" aria-live="polite">
      <p className="text-ink text-sm">
        <span className="font-display text-2xl font-semibold tabular-nums">{number.format(s.total)}</span>{" "}
        {s.total === 1 ? "photo" : "photos"} in this folder
      </p>
      <ProgressRow
        label="Ready in the gallery"
        value={s.ready}
        total={s.total}
        note={s.processing ? `${number.format(s.processing)} processing` : undefined}
      />
      <ProgressRow
        label="Saved to Google Drive"
        value={s.in_drive}
        total={s.total}
        note={driveNote || undefined}
      />
      {s.failed > 0 ? (
        <div className="space-y-1 text-sm">
          <p className="text-danger">
            {number.format(s.failed)} {s.failed === 1 ? "photo couldn't" : "photos couldn't"} be processed
          </p>
          <ul className="max-h-40 space-y-1 overflow-y-auto">
            {s.failed_photos.map((p) => (
              <li key={p.id} className="flex items-center gap-2">
                <span className="text-ink-soft min-w-0 flex-1 truncate">
                  {p.filename}
                  {p.error ? <span className="text-ink-muted">: {p.error}</span> : null}
                </span>
                {can("media.manage") ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    aria-label={`Remove ${p.filename}`}
                    onClick={() => void remove(p.id)}
                  >
                    <Trash2 className="size-3.5" aria-hidden />
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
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
  const [cullBusy, setCullBusy] = useState(false);
  const [visibilityBusy, setVisibilityBusy] = useState(false);
  const space = useDriveSpace(active ?? folders.data?.[0]?.id ?? null, drive.data?.connected ?? false);
  if (folders.isPending) return <RowsSkeleton rows={2} />;
  if (folders.isError) return <ErrorState error={folders.error} onRetry={() => folders.refetch()} />;
  const current = active ?? folders.data[0]?.id ?? null;
  const currentFolder = folders.data.find((f) => f.id === current);

  async function copyCullCode() {
    setCullBusy(true);
    try {
      const connection = await call(api.POST("/api/v1/cull/connection"));
      await navigator.clipboard.writeText(connection.token);
      toast.success("Connection code copied. Paste it in Slate Cull.");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn’t copy the Slate Cull connection code.");
    } finally {
      setCullBusy(false);
    }
  }

  async function changeVisibility() {
    if (!currentFolder) return;
    setVisibilityBusy(true);
    try {
      await call(
        api.PATCH("/api/v1/media/folders/{folder_id}", {
          params: { path: { folder_id: currentFolder.id } },
          body: { hidden: !currentFolder.hidden },
        }),
      );
      await qc.invalidateQueries({ queryKey: mediaKeys.folders(orderId) });
      toast.success(
        currentFolder.hidden ? "Folder visible in the gallery." : "Folder hidden from the gallery.",
      );
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn’t change gallery visibility.");
    } finally {
      setVisibilityBusy(false);
    }
  }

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
    if (current) void qc.invalidateQueries({ queryKey: mediaKeys.summary(current) });
  };

  return (
    <div className="space-y-4">
      {can("media.manage") && (
        <div className="flex flex-wrap items-center gap-2">
          {can("bookings.read_all") ? (
            <Button variant="outline" size="sm" disabled={cullBusy} onClick={copyCullCode}>
              Copy Slate Cull connection code
            </Button>
          ) : null}
          <Button
            variant="outline"
            size="sm"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(
                  new URL(`/bookings/${orderId}?tab=photos`, window.location.origin).href,
                );
                toast.success("Booking Photos link copied for Slate Cull.");
              } catch {
                toast.error("Couldn’t copy. Use the booking URL in your browser’s address bar.");
              }
            }}
          >
            Copy booking link for Slate Cull
          </Button>
        </div>
      )}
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
      <DriveChooser orderId={orderId} folder={currentFolder ?? null} canManage={can("media.manage")} />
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
              {f.hidden ? " (private)" : ""}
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
        <EmptyState tone="peacock" title="No folders yet" body="Add a folder to start uploading photos." />
      ) : null}
      {current ? (
        <Panel className="space-y-5">
          {can("media.manage") && currentFolder ? (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-ink-muted text-sm">
                {currentFolder.hidden ? "Private to your studio" : "Visible when this gallery is shared"}
              </span>
              <Button size="sm" variant="outline" disabled={visibilityBusy} onClick={changeVisibility}>
                {currentFolder.hidden ? "Show folder in gallery" : "Hide folder from gallery"}
              </Button>
            </div>
          ) : null}
          {drive.data?.connected ? (
            <div className="flex flex-wrap items-center justify-between gap-2">
              {space.data ? <DriveSpaceLine space={space.data} /> : <span />}
              <DriveImportButton folderId={current} onQueued={refresh} />
            </div>
          ) : null}
          <Uploader
            folderId={current}
            orderId={orderId}
            folderName={currentFolder?.name ?? ""}
            space={space.data}
            onDone={refresh}
          />
          <FolderProgress folderId={current} />
        </Panel>
      ) : null}
    </div>
  );
}
