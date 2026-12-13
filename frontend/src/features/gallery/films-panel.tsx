"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Film, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";

const ACCEPT = "video/mp4,video/quicktime,video/webm";
const MAX = 4 * 1024 ** 3;

function size(bytes: number): string {
  return bytes >= 1024 ** 3
    ? `${(bytes / 1024 ** 3).toFixed(1)} GB`
    : `${Math.max(1, Math.round(bytes / 1024 ** 2))} MB`;
}

/** Films in the gallery: the wedding film, teaser or reels, played and saved from the client gallery. */
export function FilmsPanel({ orderId }: { orderId: string }) {
  const qc = useQueryClient();
  const queryKey = ["gallery", orderId, "videos"];
  const films = useQuery({
    queryKey,
    queryFn: () =>
      call(
        api.GET("/api/v1/galleries/orders/{order_id}/videos", { params: { path: { order_id: orderId } } }),
      ),
  });
  const input = useRef<HTMLInputElement>(null);
  const [title, setTitle] = useState("");
  const [progress, setProgress] = useState<number | null>(null);

  async function upload(file: File) {
    if (file.size > MAX) return toast.error("Films up to 4 GB. Share longer ones as a link instead.");
    const type = file.type as S["VideoUploadIn"]["content_type"];
    if (!ACCEPT.split(",").includes(type)) return toast.error("Use an MP4, MOV or WebM file.");
    setProgress(0);
    try {
      const ticket = await call(
        api.POST("/api/v1/galleries/orders/{order_id}/videos/upload", {
          params: { path: { order_id: orderId } },
          body: { content_type: type, size_bytes: file.size },
        }),
      );
      // XHR, not fetch, so the studio sees progress on a large file.
      await new Promise<void>((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open(ticket.method, ticket.upload_url);
        for (const [k, v] of Object.entries(ticket.headers)) xhr.setRequestHeader(k, v);
        xhr.upload.onprogress = (e) =>
          e.lengthComputable && setProgress(Math.round((e.loaded / e.total) * 100));
        xhr.onload = () => (xhr.status < 300 ? resolve() : reject(new Error(String(xhr.status))));
        xhr.onerror = () => reject(new Error("network"));
        xhr.send(file);
      });
      const list = await call(
        api.POST("/api/v1/galleries/orders/{order_id}/videos", {
          params: { path: { order_id: orderId } },
          body: { key: ticket.key, title: title.trim() || file.name.replace(/\.[^.]+$/, "").slice(0, 120) },
        }),
      );
      qc.setQueryData(queryKey, list);
      setTitle("");
      toast.success("Film added to the gallery");
    } catch (e) {
      toast.error(
        e instanceof ApiError ? e.message : "The film didn't upload. Check the connection and try again.",
      );
    } finally {
      setProgress(null);
      if (input.current) input.current.value = "";
    }
  }

  async function remove(film: S["VideoOut"]) {
    try {
      const list = await call(
        api.DELETE("/api/v1/galleries/orders/{order_id}/videos/{video_id}", {
          params: { path: { order_id: orderId, video_id: film.id } },
        }),
      );
      qc.setQueryData(queryKey, list);
      toast.success(`${film.title} removed`);
    } catch (e) {
      showError(e, "Couldn't remove the film.");
    }
  }

  return (
    <Panel className="space-y-4">
      <div>
        <h3 className="text-subsection text-ink font-semibold">Films</h3>
        <p className="text-ink-soft text-sm">
          The wedding film, teaser or reels. The family watches them in the gallery, and saves them when
          downloads are on.
        </p>
      </div>
      {films.data?.length ? (
        <ul className="divide-line divide-y">
          {films.data.map((f) => (
            <li key={f.id} className="flex items-center justify-between gap-3 py-2.5">
              <span className="flex min-w-0 items-center gap-2">
                <Film className="text-ink-muted size-4 shrink-0" aria-hidden />
                <span className="text-ink truncate text-sm font-medium">{f.title}</span>
                <span className="text-ink-muted text-caption tabular-nums">{size(f.size_bytes)}</span>
              </span>
              <Button
                type="button"
                size="icon-sm"
                variant="ghost"
                aria-label={`Remove ${f.title}`}
                onClick={() => remove(f)}
              >
                <Trash2 aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-ink-muted text-sm">No films yet.</p>
      )}
      <div className="flex flex-wrap items-end gap-2">
        <div className="min-w-56 flex-1 space-y-1.5">
          <Label htmlFor="film-title">Title</Label>
          <Input
            id="film-title"
            placeholder="e.g. Wedding film"
            maxLength={120}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
        </div>
        <input
          ref={input}
          type="file"
          accept={ACCEPT}
          className="sr-only"
          id="film-file"
          onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])}
        />
        <Button
          type="button"
          variant="outline"
          disabled={progress !== null || (films.data?.length ?? 0) >= 20}
          onClick={() => input.current?.click()}
        >
          <Upload data-icon="inline-start" aria-hidden />
          {progress !== null ? `Uploading ${progress}%` : "Upload a film"}
        </Button>
      </div>
      <p className="text-ink-muted text-caption">MP4, MOV or WebM, up to 4 GB each, 20 per gallery.</p>
    </Panel>
  );
}
