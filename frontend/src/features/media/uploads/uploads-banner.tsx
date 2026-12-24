"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { Button, buttonVariants } from "@/components/ui/button";
import { useMe } from "@/features/auth/me-context";
import { shareQueue } from "@/features/shares/share-uploads";
import { cn } from "@/lib/utils";

import { PHOTO_ACCEPT } from "../folder-files";
import { uploads, useUploadQueue } from ".";
import type { UploadManager } from "./manager";
import { progressNote } from "./progress-note";
import { pickFiles, pickFolder, withoutSource, type Picked } from "./sources";

const number = new Intl.NumberFormat("en-IN");
const ACTIVE = new Set(["queued", "uploading", "offline"]);

/**
 * Upload progress on every page of the app (uploads carry on while the studio works elsewhere),
 * and the way back in after a reload or a shutdown: reopen the saved files, or choose them again.
 */
export function UploadsBanner() {
  return (
    <>
      <QueueBanner queue={uploads} noun="photo" accept={PHOTO_ACCEPT} page="photos" />
      <QueueBanner queue={shareQueue} noun="shared file" page="share" />
    </>
  );
}

function QueueBanner({
  queue,
  noun,
  accept,
  page,
}: {
  queue: UploadManager;
  noun: string;
  accept?: string;
  page: "photos" | "share";
}) {
  const me = useMe();
  const owner = `${me.user.id}:${me.active_studio?.id ?? ""}`;
  const rows = useUploadQueue(queue, owner);
  const count = (n: number) => `${number.format(n)} ${noun}${n === 1 ? "" : "s"}`;
  const href = (id: string) => (page === "share" ? `/shares/${id}` : `/bookings/${id}?tab=photos`);
  const filesInput = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);

  const active = rows.filter((r) => ACTIVE.has(r.state));
  const waiting = rows.filter((r) => r.state === "needs_file");
  const failed = rows.filter((r) => r.state === "failed");
  const done = rows.filter((r) => r.state === "done" && r.current);

  function supplied(picked: Picked[]) {
    const matched = queue.supply(picked);
    const left = waiting.length - matched;
    if (matched === 0)
      toast.error("None of those files are waiting to upload. Choose the same files as before.");
    else if (left > 0) toast.info(`${matched} will continue. ${left} still need their files.`);
  }

  async function reopenSaved() {
    setBusy(true);
    const reopened = await queue.reopenAll(true);
    setBusy(false);
    if (reopened < waiting.length) {
      toast.info(
        reopened
          ? `${reopened} continued. Choose the files for the other ${waiting.length - reopened}.`
          : "Allow access to the files, or choose them again.",
      );
    }
  }

  async function choose(kind: "files" | "folder") {
    // a share can hold any kind of file: the plain picker shows them all
    const picked = page === "share" ? null : kind === "files" ? await pickFiles() : await pickFolder();
    if (picked === null)
      (kind === "files" ? filesInput : folderInput).current?.click(); // no handles here
    else if (picked.length) supplied(picked);
  }

  if (active.length > 0) {
    const lot = [...active, ...done];
    const total = lot.reduce((sum, r) => sum + r.size, 0);
    const loaded = lot.reduce((sum, r) => sum + r.loaded, 0);
    const percent = total ? Math.floor((loaded / total) * 100) : 0;
    const offline = !queue.isOnline || active.some((r) => r.state === "offline");
    const note = offline ? "" : progressNote(queue.speed, total - loaded);
    const comingBack = active.filter((r) => r.comingBack).length;
    const orders = new Set(active.map((r) => r.orderId));
    return (
      <div
        role="status"
        className={cn(
          "text-ink mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-lg border px-4 py-3 text-sm",
          offline ? "border-warning/25 bg-warning-subtle" : "border-info/25 bg-info-subtle",
        )}
      >
        <div className="min-w-0 flex-1 space-y-1.5">
          <p>
            {offline
              ? `Waiting for the internet connection. ${count(active.length)} will carry on automatically.`
              : `${number.format(done.length)} of ${count(lot.length)} uploaded and checked: ${percent}%`}
          </p>
          <span className="bg-line block h-1.5 max-w-md overflow-hidden rounded-full" aria-hidden>
            <span className="bg-oxblood block h-full" style={{ width: `${percent}%` }} />
          </span>
          <p className="text-ink-soft text-caption tabular-nums">
            {note ? `${note}. ` : ""}
            {comingBack && !offline ? `${count(comingBack)} will be tried again automatically. ` : ""}Keep
            this tab open. You can use the rest of the app meanwhile.
          </p>
        </div>
        {orders.size === 1 ? (
          <Link href={href([...orders][0]!)} className={buttonVariants({ size: "sm", variant: "outline" })}>
            View {page}
          </Link>
        ) : null}
      </div>
    );
  }

  if (failed.length > 0) {
    const orders = new Set(failed.map((r) => r.orderId));
    return (
      <div
        role="alert"
        className="border-danger/25 bg-danger-subtle text-ink mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-lg border px-4 py-3 text-sm"
      >
        <p className="min-w-0">
          {count(failed.length)} didn&apos;t upload.{" "}
          <span className="text-ink-soft">
            {failed[0]?.error} Keep the originals until {failed.length === 1 ? "it's" : "they're"} uploaded.
          </span>
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" onClick={() => queue.retryFailed()}>
            Try again
          </Button>
          {orders.size === 1 ? (
            <Link href={href([...orders][0]!)} className={buttonVariants({ size: "sm", variant: "outline" })}>
              View {page}
            </Link>
          ) : null}
        </div>
      </div>
    );
  }

  if (waiting.length === 0) {
    if (done.length === 0) return null;
    return (
      <div
        role="status"
        className="border-success/25 bg-success-subtle text-ink mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-lg border px-4 py-3 text-sm"
      >
        <p className="min-w-0">
          {done.length === 1 ? `Your ${noun} is` : `All ${count(done.length)} are`} in Google Drive.{" "}
          <span className="text-ink-soft">Each one was checked with Google after it arrived.</span>
        </p>
        <Button size="sm" variant="ghost" onClick={() => queue.dismissFinished()}>
          Dismiss
        </Button>
      </div>
    );
  }

  const reopenable = waiting.some((r) => r.canReopen);
  return (
    <div className="border-warning/25 bg-warning-subtle text-ink mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-lg border px-4 py-3 text-sm">
      <p className="min-w-0">
        {count(waiting.length)} left to upload. Continue?{" "}
        <span className="text-ink-soft">
          {reopenable
            ? "They pick up where they stopped."
            : "Choose the same files or folder; finished ones are skipped and the rest pick up where they stopped."}
        </span>
      </p>
      <div className="flex flex-wrap items-center gap-2">
        {reopenable ? (
          <Button size="sm" disabled={busy} onClick={() => void reopenSaved()}>
            {busy ? "Opening files…" : "Continue"}
          </Button>
        ) : (
          <>
            <Button size="sm" variant="outline" onClick={() => void choose("files")}>
              Choose files
            </Button>
            <Button size="sm" variant="outline" onClick={() => void choose("folder")}>
              Choose folder
            </Button>
          </>
        )}
        <Button size="sm" variant="ghost" onClick={() => void queue.forgetWaiting()}>
          Discard
        </Button>
      </div>
      <input
        ref={filesInput}
        type="file"
        multiple
        accept={accept}
        className="sr-only"
        tabIndex={-1}
        aria-label={`Choose the unfinished ${noun}s again`}
        onChange={(e) => {
          if (e.target.files) supplied(withoutSource(e.target.files));
          e.target.value = "";
        }}
      />
      <input
        ref={(el) => {
          folderInput.current = el;
          el?.setAttribute("webkitdirectory", "");
        }}
        type="file"
        multiple
        className="sr-only"
        tabIndex={-1}
        aria-label={`Choose the folder of unfinished ${noun}s again`}
        onChange={(e) => {
          if (e.target.files) supplied(withoutSource(e.target.files));
          e.target.value = "";
        }}
      />
    </div>
  );
}
