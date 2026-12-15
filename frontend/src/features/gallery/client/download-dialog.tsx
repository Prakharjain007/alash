"use client";

import { Download, ExternalLink } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { cn } from "@/lib/utils";

import { TAP } from "./shared";

export type DownloadScope = "all" | "picks" | "favourites";

const SCOPES: { value: DownloadScope; label: string; hint: string }[] = [
  { value: "all", label: "Whole wedding", hint: "Every photo in the gallery" },
  { value: "picks", label: "My album picks", hint: "Photos you marked for the album" },
  { value: "favourites", label: "My favourites", hint: "Photos you hearted" },
];

const POLL_MS = 2500;
const GIVE_UP_MS = 5 * 60_000;
const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
const deadline = () => Date.now() + GIVE_UP_MS;
const pastDeadline = (at: number) => Date.now() > at;

/**
 * The couple's downloads. Web size comes as ZIPs of up to 300 photos from our storage; originals
 * open read-only in the studio's Google Drive (they never pass through our servers).
 */
export function DownloadDialog({
  code,
  originals,
  open,
  onOpenChange,
  onStart,
}: {
  code: string;
  /** The studio lets the family download full-size originals. */
  originals: boolean;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onStart: () => void;
}) {
  const [scope, setScope] = useState<DownloadScope>("all");
  const [busy, setBusy] = useState<"zip" | "drive" | null>(null);
  const [parts, setParts] = useState<number | null>(null);
  const [drive, setDrive] = useState<S["DriveLinkOut"] | null>(null);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  function choose(next: DownloadScope) {
    setScope(next);
    setParts(null);
    setDrive(null);
  }

  async function zip(part: number) {
    onStart();
    setBusy("zip");
    const giveUp = deadline();
    try {
      while (alive.current) {
        const out = await call(
          api.GET("/api/v1/g/{code}/zip", { params: { path: { code }, query: { scope, part } } }),
        );
        setParts(out.parts ?? 1);
        if (out.ready && out.url) {
          window.location.assign(out.url);
          break;
        }
        if (pastDeadline(giveUp)) {
          toast.error("The ZIP is taking longer than usual. Try again in a few minutes.");
          break;
        }
        await wait(POLL_MS);
      }
    } catch (e) {
      showError(e, "Couldn't prepare the download. Try again.");
    } finally {
      if (alive.current) setBusy(null);
    }
  }

  async function originalsFromDrive() {
    onStart();
    setBusy("drive");
    const giveUp = deadline();
    try {
      while (alive.current) {
        const out = await call(
          api.GET("/api/v1/g/{code}/drive-links", { params: { path: { code }, query: { scope } } }),
        );
        if (out.status !== "preparing") {
          setDrive(out);
          if (out.status === "failed") {
            toast.error(out.error ?? "Couldn't get the originals ready. Try again later.");
          }
          break;
        }
        if (pastDeadline(giveUp)) {
          toast.error("Getting the originals ready is taking a while. Try again in a few minutes.");
          break;
        }
        await wait(POLL_MS);
      }
    } catch (e) {
      showError(e, "Couldn't get the originals. Try again.");
    } finally {
      if (alive.current) setBusy(null);
    }
  }

  const links = drive?.status === "ready" ? (drive.links ?? []) : [];
  const partList = parts && parts > 1 ? Array.from({ length: parts }, (_, i) => i) : [0];
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Download photos</DialogTitle>
          <DialogDescription>Choose which photos, then the size you want.</DialogDescription>
        </DialogHeader>
        <fieldset className="space-y-2">
          <legend className="sr-only">Which photos</legend>
          {SCOPES.map((s) => (
            <label
              key={s.value}
              className={cn(
                "flex min-h-11 cursor-pointer items-center gap-3 rounded-lg border px-3 py-2.5",
                scope === s.value
                  ? "border-burgundy bg-champagne-subtle"
                  : "border-line hover:bg-surface-sunken",
              )}
            >
              <input
                type="radio"
                name="download-scope"
                value={s.value}
                checked={scope === s.value}
                onChange={() => choose(s.value)}
                className="accent-burgundy size-4"
              />
              <span className="min-w-0">
                <span className="block text-sm font-medium">{s.label}</span>
                <span className="text-caption text-ink-soft block">{s.hint}</span>
              </span>
            </label>
          ))}
        </fieldset>

        <div className="space-y-4">
          <section aria-labelledby="dl-web">
            <h3 id="dl-web" className="text-subsection font-semibold">
              Web size
            </h3>
            <p className="text-caption text-ink-soft">
              Sharp on phones and screens, in ZIPs of up to 300 photos.
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              {partList.map((part) => (
                <Button
                  key={part}
                  type="button"
                  variant="outline"
                  className={cn(TAP, "gap-2")}
                  disabled={busy !== null}
                  onClick={() => void zip(part)}
                >
                  <Download className="size-4" aria-hidden />
                  {busy === "zip"
                    ? "Preparing ZIP…"
                    : partList.length > 1
                      ? `Part ${part + 1} of ${partList.length}`
                      : "Web size (ZIP)"}
                </Button>
              ))}
            </div>
          </section>

          {originals ? (
            <section aria-labelledby="dl-originals">
              <h3 id="dl-originals" className="text-subsection font-semibold">
                Originals
              </h3>
              <p className="text-caption text-ink-soft">
                Full size, opened in the studio&apos;s Google Drive. Google zips big folders into parts of
                about 2 GB, so a laptop works best.
              </p>
              {links.length ? (
                <ul className="mt-2 space-y-2" aria-label="Originals in Google Drive">
                  {links.map((l) => (
                    <li key={l.url}>
                      <a
                        href={l.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="border-line hover:bg-surface-sunken flex min-h-11 items-center justify-between gap-3 rounded-lg border px-3 py-2 text-sm font-medium"
                      >
                        <span className="min-w-0 truncate">{l.label}</span>
                        <ExternalLink className="size-4 shrink-0" aria-hidden />
                      </a>
                    </li>
                  ))}
                </ul>
              ) : (
                <Button
                  type="button"
                  variant="outline"
                  className={cn(TAP, "mt-2 gap-2")}
                  disabled={busy !== null}
                  onClick={() => void originalsFromDrive()}
                >
                  <ExternalLink className="size-4" aria-hidden />
                  {busy === "drive" ? "Getting them ready…" : "Originals (Google Drive)"}
                </Button>
              )}
              {drive?.status === "ready" ? (
                <p className="text-caption text-ink-soft mt-2">
                  {drive.skipped ? `${drive.skipped} photos are still on their way to Drive. ` : ""}
                  {drive.expires_at
                    ? `This link works until ${new Date(drive.expires_at).toLocaleDateString("en-IN", {
                        day: "numeric",
                        month: "short",
                      })}.`
                    : "This link works while the gallery is open."}
                </p>
              ) : null}
            </section>
          ) : null}
        </div>
      </DialogContent>
    </Dialog>
  );
}
