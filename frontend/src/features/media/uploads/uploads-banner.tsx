"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { Button, buttonVariants } from "@/components/ui/button";
import { useMe } from "@/features/auth/me-context";
import { cn } from "@/lib/utils";

import { PHOTO_ACCEPT } from "../folder-files";
import { uploads, useUploadQueue } from ".";
import { progressNote } from "./progress-note";
import { pickFiles, pickFolder, withoutSource, type Picked } from "./sources";

const ACTIVE = new Set(["queued", "uploading", "offline"]);

/**
 * Upload progress on every page of the app (uploads carry on while the studio works elsewhere),
 * and the way back in after a reload or a shutdown: reopen the saved files, or choose them again.
 */
export function UploadsBanner() {
  const me = useMe();
  const owner = `${me.user.id}:${me.active_studio?.id ?? ""}`;
  const rows = useUploadQueue(owner);
  const filesInput = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);

  const active = rows.filter((r) => ACTIVE.has(r.state));
  const waiting = rows.filter((r) => r.state === "needs_file");
  if (active.length === 0 && waiting.length === 0) return null;

  function supplied(picked: Picked[]) {
    const matched = uploads.supply(picked);
    const left = waiting.length - matched;
    if (matched === 0)
      toast.error("None of those files are waiting to upload. Choose the same files as before.");
    else if (left > 0) toast.info(`${matched} will continue. ${left} still need their files.`);
  }

  async function reopenSaved() {
    setBusy(true);
    const reopened = await uploads.reopenAll(true);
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
    const picked = kind === "files" ? await pickFiles() : await pickFolder();
    if (picked === null)
      (kind === "files" ? filesInput : folderInput).current?.click(); // no handles here
    else if (picked.length) supplied(picked);
  }

  if (active.length > 0) {
    const total = active.reduce((sum, r) => sum + r.size, 0);
    const loaded = active.reduce((sum, r) => sum + r.loaded, 0);
    const percent = total ? Math.floor((loaded / total) * 100) : 0;
    const offline = !uploads.isOnline || active.some((r) => r.state === "offline");
    const note = offline ? "" : progressNote(uploads.speed, total - loaded);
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
              ? `Waiting for the internet connection. ${active.length} ${active.length === 1 ? "photo" : "photos"} will carry on by themselves.`
              : `Uploading ${active.length} ${active.length === 1 ? "photo" : "photos"}: ${percent}%`}
          </p>
          <span className="bg-line block h-1.5 max-w-md overflow-hidden rounded-full" aria-hidden>
            <span className="bg-oxblood block h-full" style={{ width: `${percent}%` }} />
          </span>
          <p className="text-ink-soft text-caption tabular-nums">
            {note ? `${note}. ` : ""}Keep this tab open. You can use the rest of the app meanwhile.
          </p>
        </div>
        {orders.size === 1 ? (
          <Link
            href={`/bookings/${[...orders][0]}?tab=photos`}
            className={buttonVariants({ size: "sm", variant: "outline" })}
          >
            View photos
          </Link>
        ) : null}
      </div>
    );
  }

  const reopenable = waiting.some((r) => r.canReopen);
  return (
    <div className="border-warning/25 bg-warning-subtle text-ink mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-lg border px-4 py-3 text-sm">
      <p className="min-w-0">
        {waiting.length} {waiting.length === 1 ? "photo" : "photos"} left to upload. Continue?{" "}
        <span className="text-ink-soft">
          {reopenable
            ? "They pick up where they stopped."
            : "Choose the same files or folder; finished photos are skipped and the rest pick up where they stopped."}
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
        <Button size="sm" variant="ghost" onClick={() => void uploads.forgetWaiting()}>
          Discard
        </Button>
      </div>
      <input
        ref={filesInput}
        type="file"
        multiple
        accept={PHOTO_ACCEPT}
        className="sr-only"
        tabIndex={-1}
        aria-label="Choose the unfinished photos again"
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
        aria-label="Choose the folder of unfinished photos again"
        onChange={(e) => {
          if (e.target.files) supplied(withoutSource(e.target.files));
          e.target.value = "";
        }}
      />
    </div>
  );
}
