"use client";

import { ImageOff } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";

/**
 * A small preview made in the browser from a file on the studio's disk: nothing is uploaded to
 * show it. Made only once the tile scrolls into view, a few at a time, and kept for the session.
 */

const EDGE = 320;
const AT_ONCE = 4;
const cache = new WeakMap<File, string | null>();
const waiting: (() => void)[] = [];
let running = 0;

function next() {
  while (running < AT_ONCE && waiting.length) {
    running++;
    waiting.shift()!();
  }
}

async function render(file: File): Promise<string | null> {
  try {
    const bitmap = await createImageBitmap(file, { resizeWidth: EDGE, resizeQuality: "low" });
    const canvas = document.createElement("canvas");
    canvas.width = bitmap.width;
    canvas.height = bitmap.height;
    canvas.getContext("2d")?.drawImage(bitmap, 0, 0);
    bitmap.close();
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.7));
    return blob ? URL.createObjectURL(blob) : null;
  } catch {
    return null; // a damaged or unsupported file
  }
}

function thumbnail(file: File): Promise<string | null> {
  if (cache.has(file)) return Promise.resolve(cache.get(file) ?? null);
  return new Promise((resolve) => {
    waiting.push(() =>
      render(file).then((url) => {
        cache.set(file, url);
        running--;
        next();
        resolve(url);
      }),
    );
    next();
  });
}

export function LocalThumb({ file, className }: { file: File; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [url, setUrl] = useState<string | null | undefined>(() =>
    cache.has(file) ? cache.get(file) : undefined,
  );

  useEffect(() => {
    if (url !== undefined || !ref.current) return;
    let live = true;
    const seen = new IntersectionObserver(
      (entries) => {
        if (!entries.some((e) => e.isIntersecting)) return;
        seen.disconnect();
        void thumbnail(file).then((made) => live && setUrl(made));
      },
      { rootMargin: "400px" },
    );
    seen.observe(ref.current);
    return () => {
      live = false;
      seen.disconnect();
    };
  }, [file, url]);

  return (
    <div ref={ref} className={cn("bg-surface-sunken relative overflow-hidden", className)}>
      {url ? (
        // eslint-disable-next-line @next/next/no-img-element -- a local blob preview, not a served image
        <img src={url} alt="" className="size-full object-cover" draggable={false} />
      ) : url === null ? (
        <span className="text-ink-muted absolute inset-0 grid place-items-center">
          <ImageOff aria-hidden className="size-5" />
        </span>
      ) : null}
    </div>
  );
}
