"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { Stat, StatGroup } from "@/components/shared/stat";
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
import { CopyButton } from "@/components/shared/copy-button";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatDate } from "@/lib/format";

import { galleryKeys } from "./api";
import { OriginalMatcher } from "./original-matcher";

type Filter = "all" | "important" | "removed" | "disagree" | "comments";

function marked(p: S["PhotoPicks"]) {
  return p.picks.filter((x) => x.mark);
}

function matches(p: S["PhotoPicks"], f: Filter): boolean {
  const picks = marked(p);
  if (f === "important") return picks.some((x) => x.mark === "important");
  if (f === "removed") return picks.some((x) => x.mark === "removed");
  if (f === "comments") return p.picks.some((x) => x.comment);
  if (f === "disagree") {
    const keep = picks.some((x) => x.mark !== "removed");
    return keep && picks.some((x) => x.mark === "removed");
  }
  return picks.length > 0 || p.picks.some((x) => x.comment);
}

/** Where the selection stands: who has submitted, how many photos are in, and the deadline. */
export function SelectionProgress({
  g,
  picks,
}: {
  g: S["GalleryOut"];
  picks: S["PhotoPicks"][] | undefined;
}) {
  const submitted = g.selectors.filter((s) => s.submitted_at).length;
  const kept = picks?.filter((p) => marked(p).some((x) => x.mark !== "removed")).length;
  const closed = g.selection_deadline && new Date(g.selection_deadline) < new Date();
  return (
    <StatGroup>
      <Stat
        label="Submitted"
        value={`${submitted} of ${g.selectors.length}`}
        featured
        hint={
          submitted === g.selectors.length && g.selectors.length > 0
            ? "Everyone has finished"
            : "Still choosing"
        }
      />
      <Stat
        label="Photos picked"
        value={kept ?? "…"}
        hint={g.pick_limit ? `Package allows ${g.pick_limit} per selector` : "No pick limit"}
      />
      <Stat
        label={closed ? "Closed on" : "Closes on"}
        value={g.selection_deadline ? formatDate(g.selection_deadline) : "No deadline"}
        tone={closed ? "warning" : "default"}
      />
    </StatGroup>
  );
}

export function usePicks(orderId: string) {
  return useQuery({
    queryKey: galleryKeys.picks(orderId),
    queryFn: () =>
      call(api.GET("/api/v1/galleries/orders/{order_id}/picks", { params: { path: { order_id: orderId } } })),
    // selectors pick on their phones while the studio watches: keep the view current
    refetchInterval: 30_000,
    refetchOnWindowFocus: true,
  });
}

type Counts = { important: number; selected: number; comments: number; removed: number; disagree: number };

/** The same sorting as the Drive export: Important wins over Selected; comments go in their own folder. */
export function pickCounts(picks: S["PhotoPicks"][]): Counts {
  const c: Counts = { important: 0, selected: 0, comments: 0, removed: 0, disagree: 0 };
  for (const p of picks) {
    const marks = new Set(marked(p).map((x) => x.mark));
    if (marks.has("important")) c.important += 1;
    else if (marks.has("selected")) c.selected += 1;
    if (p.picks.some((x) => x.comment?.trim())) c.comments += 1;
    if (marks.has("removed")) c.removed += 1;
    if (matches(p, "disagree")) c.disagree += 1;
  }
  return c;
}

/**
 * Everyone's marks as numbers, and the selection as a download. The originals are copied inside the
 * studio's Google Drive into Selected/Important, Selected/Selected and Selected/With comments (with
 * Comments.txt), split by function, so the studio downloads the whole folder from Drive.
 */
export function MergedPicks({
  orderId,
  picks,
  driveUrls,
  deleteOn,
  sizeGb,
  canExport,
}: {
  orderId: string;
  picks: ReturnType<typeof usePicks>;
  driveUrls: string[];
  /** When the Selected copies go to the studio's Drive bin (they use its storage). */
  deleteOn?: string | null;
  sizeGb?: number | null;
  canExport: boolean;
}) {
  const refresh = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [confirmClean, setConfirmClean] = useState(false);
  if (picks.isPending) return <RowsSkeleton rows={2} />;
  if (picks.isError) return <ErrorState error={picks.error} onRetry={() => picks.refetch()} />;
  const c = pickCounts(picks.data);
  if (c.important + c.selected + c.comments + c.removed === 0)
    return (
      <EmptyState
        tone="peacock"
        title="Nothing picked yet"
        body="Counts appear here as soon as anyone starts choosing. Send the selectors their links from the list above."
      />
    );

  const pickedNames = picks.data
    .filter((photo) => photo.picks.some(({ mark }) => mark === "selected" || mark === "important"))
    .map((photo) => photo.filename);
  async function exportToDrive() {
    setBusy(true);
    try {
      const r = await call(
        api.POST("/api/v1/galleries/orders/{order_id}/export", { params: { path: { order_id: orderId } } }),
      );
      await refresh.invalidateQueries({ queryKey: galleryKeys.gallery(orderId) });
      if (r.queued) toast.success(`Copying ${r.queued} photos into the Selected folder in Drive`);
      else toast.message("None of these photos are in Drive yet. Try again once uploads finish.");
      if (r.queued && r.skipped_not_in_drive)
        toast.message(`${r.skipped_not_in_drive} photos aren't in Drive yet; copy again later to add them.`);
    } catch (e) {
      showError(e, "Couldn't start the copy.");
    } finally {
      setBusy(false);
    }
  }

  async function cleanUp() {
    try {
      const r = await call(
        api.POST("/api/v1/galleries/orders/{order_id}/export/cleanup", {
          params: { path: { order_id: orderId } },
        }),
      );
      await refresh.invalidateQueries({ queryKey: galleryKeys.gallery(orderId) });
      if (r.queued) toast.success("The Selected copies are going to your Drive bin");
    } catch (e) {
      showError(e, "Couldn't delete the copies.");
    }
  }

  return (
    <div className="space-y-4">
      <StatGroup>
        <Stat label="Important" value={c.important} featured hint="Marked important by anyone" />
        <Stat label="Selected" value={c.selected} hint="Selected, not important" />
        <Stat label="With comments" value={c.comments} hint="Comments are listed in Comments.txt" />
        <Stat label="Marked remove" value={c.removed} hint="Not copied" />
        <Stat
          label="Selectors disagree"
          value={c.disagree}
          tone={c.disagree ? "warning" : "default"}
          hint="Kept by one, removed by another"
        />
      </StatGroup>
      <Panel className="flex flex-wrap items-center justify-between gap-4">
        <div className="max-w-prose min-w-0 space-y-1">
          <h3 className="text-subsection font-semibold">Download the selection</h3>
          <p className="text-ink-soft text-sm">
            Copies the originals into the wedding&apos;s{" "}
            <span className="text-ink font-medium">Selected</span> folder in Drive, sorted into Important,
            Selected and With comments (with a Comments.txt), each split by function. Then download the folder
            from Drive. Copy again after changes: Drive follows the latest picks.
          </p>
          {deleteOn && driveUrls.length ? (
            <p className="text-warning text-sm font-medium">
              Copies in Drive{sizeGb ? ` (about ${sizeGb} GB)` : ""} deleted on {formatDate(deleteOn)} to free
              your storage. Download them before then.
            </p>
          ) : null}
        </div>
        {canExport && pickedNames.length > 0 && <OriginalMatcher names={pickedNames} />}
        <div className="flex flex-wrap gap-2">
          {canExport && c.selected + c.important > 0 ? (
            <CopyButton
              variant="outline"
              text={() => pickedNames.join("\n")}
              toastMessage={`Copied filenames for ${pickedNames.length} photos`}
            >
              Copy picked filenames
            </CopyButton>
          ) : null}
          {pickedNames.length > 0 ? (
            <Button
              variant="outline"
              onClick={() => {
                const url = URL.createObjectURL(
                  new Blob([JSON.stringify(pickedNames)], { type: "application/json" }),
                );
                const link = document.createElement("a");
                link.href = url;
                link.download = "studio-slate-album-picks.json";
                link.click();
                window.setTimeout(() => URL.revokeObjectURL(url), 1000);
              }}
            >
              Download picks for Slate Cull
            </Button>
          ) : null}
          {driveUrls.map((url, i) => (
            <a
              key={url}
              href={url}
              target="_blank"
              rel="noopener noreferrer"
              className={buttonVariants({ variant: "outline" })}
            >
              Open in Drive{driveUrls.length > 1 ? ` (${i + 1})` : ""}
            </a>
          ))}
          {canExport && driveUrls.length ? (
            <Button variant="outline" onClick={() => setConfirmClean(true)}>
              I&apos;ve downloaded it
            </Button>
          ) : null}
          {canExport ? (
            <Button disabled={busy} onClick={() => void exportToDrive()}>
              {busy ? "Starting…" : driveUrls.length ? "Copy again to Drive" : "Copy to Drive"}
            </Button>
          ) : null}
        </div>
      </Panel>
      <AlertDialog open={confirmClean} onOpenChange={setConfirmClean}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete the Selected copies now?</AlertDialogTitle>
            <AlertDialogDescription>
              The copies in the Selected folder go to your Google Drive bin, which frees the space once Google
              empties it. The originals in the function folders stay. You can copy to Drive again anytime.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep them</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                setConfirmClean(false);
                void cleanUp();
              }}
            >
              Delete the copies
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
