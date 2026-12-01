"use client";

import { useQueryClient } from "@tanstack/react-query";
import { HardDrive, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

import { mediaKeys } from "./api";

const GB = 1024 ** 3;

/** "3.4 GB" / "850 MB", in the studio's language. */
export function formatBytes(bytes: number) {
  if (bytes >= GB) return `${(bytes / GB).toLocaleString("en-IN", { maximumFractionDigits: 1 })} GB`;
  return `${Math.round(bytes / 1024 ** 2).toLocaleString("en-IN")} MB`;
}

/** True when photos this big won't fit in the folder's Drive (unknown or unlimited room fits). */
export function wontFit(space: S["DriveSpaceOut"] | undefined, bytes: number) {
  if (!space?.connection_id) return false;
  return space.full || (space.free_bytes !== null && bytes > space.free_bytes);
}

/**
 * Above the drop zone: which Google account this folder's originals go to and the room left, so
 * a studio never finds out mid-wedding. A full Drive turns into a warning with what to do.
 */
export function DriveSpaceLine({ space }: { space: S["DriveSpaceOut"] }) {
  if (!space.connection_id) return null;
  const room = space.free_bytes === null ? null : formatBytes(space.free_bytes);
  if (space.full)
    return (
      <div
        role="status"
        className="border-warning/30 bg-warning-subtle text-ink rounded-lg border px-4 py-3 text-sm"
      >
        <p className="flex items-start gap-2 font-medium">
          <TriangleAlert className="text-warning mt-0.5 size-4 shrink-0" aria-hidden />
          {space.google_email} is full.
        </p>
        <p className="text-ink-soft mt-1">
          New photos still upload and the gallery works; their originals are kept safely and saved to Drive
          once there is room.{" "}
          {space.spillover && space.others.some((o) => !o.full)
            ? "They will go to your next Google Drive with space. "
            : null}
          <Link href="/settings/drive" className="text-ink font-medium underline underline-offset-4">
            Free up space or connect another Google account
          </Link>
        </p>
      </div>
    );
  return (
    <p className="text-ink-soft flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
      <HardDrive className="text-burgundy size-4" aria-hidden />
      <span>
        Originals go to <span className="text-ink font-medium">{space.google_email}</span>
        {room ? `, ${room} free` : ""}.
      </span>
    </p>
  );
}

/**
 * Asked before an upload that won't fit: send this folder to a Drive with room, connect another
 * account, or upload anyway (the photos are safe and their originals wait for room).
 */
export function NoRoomDialog({
  open,
  space,
  bytes,
  count,
  folder,
  orderId,
  onUpload,
  onCancel,
}: {
  open: boolean;
  space: S["DriveSpaceOut"] | undefined;
  bytes: number;
  count: number;
  folder: { id: string; name: string } | null;
  orderId: string;
  onUpload: () => void;
  onCancel: () => void;
}) {
  const qc = useQueryClient();
  if (!space || !folder) return null;
  const roomy = space.others.filter((o) => !o.full && (o.free_bytes === null || o.free_bytes >= bytes));

  async function sendTo(id: string, email: string | null) {
    try {
      await call(
        api.PATCH("/api/v1/media/folders/{folder_id}", {
          params: { path: { folder_id: folder!.id } },
          body: { drive_connection_id: id },
        }),
      );
      await Promise.all([
        qc.invalidateQueries({ queryKey: mediaKeys.folders(orderId) }),
        qc.invalidateQueries({ queryKey: ["media", "drive-space", folder!.id] }),
      ]);
      toast.success(`${folder!.name} now goes to ${email ?? "the other Drive"}`);
      onUpload();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't change the Drive.");
    }
  }

  return (
    <Dialog open={open} onOpenChange={(o) => (o ? null : onCancel())}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Not enough room in Google Drive</DialogTitle>
          <DialogDescription>
            {count} {count === 1 ? "photo" : "photos"} ({formatBytes(bytes)}) won&apos;t fit in{" "}
            {space.google_email}
            {space.full ? ", which is full" : `, which has ${formatBytes(space.free_bytes ?? 0)} free`}.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-2">
          {roomy.map((o) => (
            <Button
              key={o.id}
              variant="outline"
              className="h-auto w-full justify-start py-2.5 text-left whitespace-normal"
              onClick={() => void sendTo(o.id, o.google_email)}
            >
              Send {folder.name} to {o.google_email}
              {o.free_bytes !== null ? ` (${formatBytes(o.free_bytes)} free)` : ""}
            </Button>
          ))}
          <Link
            href="/settings/drive"
            className="text-burgundy block py-1 text-sm underline-offset-4 hover:underline"
          >
            Connect another Google account
          </Link>
          <p className="text-ink-muted text-caption">
            Uploading anyway is safe: the gallery and face search work straight away, and originals are saved
            to Drive {space.spillover ? "on your next Drive with room, or " : ""}once there is space.
          </p>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onCancel}>
            Cancel
          </Button>
          <Button onClick={onUpload}>Upload anyway</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** How full one Google account is, from Google's own figures. */
export function StorageBar({ account: a }: { account: S["DriveAccountOut"] }) {
  if (a.quota_used === null || a.quota_used === undefined || !a.quota_checked_at) return null;
  if (!a.quota_limit)
    return <p className="text-ink-muted text-caption">{formatBytes(a.quota_used)} used, no storage limit</p>;
  const pct = Math.min(100, Math.round((a.quota_used / a.quota_limit) * 100));
  return (
    <div className="w-64 max-w-full space-y-1">
      <div
        className="bg-surface-sunken h-1.5 overflow-hidden rounded-full"
        role="meter"
        aria-label={`${a.google_email ?? "Drive"} storage used`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
      >
        <div
          className={cn("h-full rounded-full", pct >= 90 ? "bg-warning" : "bg-oxblood")}
          style={{ width: `${pct}%` }}
        />
      </div>
      <p className="text-ink-muted text-caption tabular-nums">
        {formatBytes(a.quota_used)} of {formatBytes(a.quota_limit)} used, {formatBytes(a.free_bytes ?? 0)}{" "}
        free
      </p>
    </div>
  );
}
