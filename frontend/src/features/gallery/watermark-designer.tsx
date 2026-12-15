"use client";

import { ImageUp } from "lucide-react";
import Link from "next/link";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { RowsSkeleton } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

import { useSaveWatermark, useWatermark } from "./api";

type Style = S["WatermarkStyle"];
type Position = Style["position"];

const POSITIONS: { value: Position; label: string }[] = [
  { value: "top_left", label: "Top left" },
  { value: "top_center", label: "Top centre" },
  { value: "top_right", label: "Top right" },
  { value: "center_left", label: "Centre left" },
  { value: "center", label: "Centre" },
  { value: "center_right", label: "Centre right" },
  { value: "bottom_left", label: "Bottom left" },
  { value: "bottom_center", label: "Bottom centre" },
  { value: "bottom_right", label: "Bottom right" },
];

/** "How it looks" line with a button that opens the designer (inside a Protection group). */
export function WatermarkLook() {
  const [open, setOpen] = useState(false);
  const q = useWatermark();
  return (
    <div className="border-line flex flex-wrap items-center gap-4 rounded-xl border p-3">
      {q.data ? (
        <div className="w-40 shrink-0" aria-label="Watermark preview" role="img">
          <Preview
            style={q.data.style}
            studioName={q.data.studio_name}
            logoUrl={q.data.logo_url}
            shape="landscape"
            photo={null}
            compact
          />
        </div>
      ) : null}
      <div className="min-w-0 flex-1 space-y-2">
        <p className="text-ink-soft text-sm">
          {q.data ? `Looks like: ${watermarkSummary(q.data.style, q.data.studio_name)}` : "Watermark look"}
        </p>
        <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
          Design watermark
        </Button>
      </div>
      <WatermarkDesigner open={open} onOpenChange={setOpen} />
    </div>
  );
}

/** One line saying how the watermark looks, for summaries. */
export function watermarkSummary(style: Style | undefined, studioName: string) {
  if (!style) return "";
  const what = style.mode === "logo" ? "your logo" : `"${style.text || studioName}"`;
  const where = POSITIONS.find((p) => p.value === style.position)?.label.toLowerCase();
  return `${what}, ${where}, ${style.size}% wide, ${style.opacity}% strength`;
}

/**
 * Designs the studio's watermark: text or logo, where it sits, how big, how strong. The preview uses
 * a plain sample or a photo the studio picks from their own device (it stays in the browser and is
 * never uploaded). One style for every gallery that has the watermark on.
 */
export function WatermarkDesigner({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const q = useWatermark(open);
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-4xl">
        <DialogHeader>
          <DialogTitle>Watermark</DialogTitle>
          <DialogDescription>
            Shown on photos that viewers and guests see. The couple and family always see clean photos.
          </DialogDescription>
        </DialogHeader>
        {q.data ? (
          <Designer key={JSON.stringify(q.data.style)} data={q.data} onDone={() => onOpenChange(false)} />
        ) : (
          <RowsSkeleton rows={3} />
        )}
      </DialogContent>
    </Dialog>
  );
}

function Designer({ data, onDone }: { data: S["WatermarkOut"]; onDone: () => void }) {
  const [style, setStyle] = useState<Style>(data.style);
  const [shape, setShape] = useState<"landscape" | "portrait">("landscape");
  const [photo, setPhoto] = useState<string | null>(null);
  const save = useSaveWatermark();
  const set = (change: Partial<Style>) => setStyle((s) => ({ ...s, ...change }));
  const noLogo = !data.logo_url;

  useEffect(() => () => void (photo && URL.revokeObjectURL(photo)), [photo]);

  async function submit() {
    try {
      await save.mutateAsync(style);
      toast.success("Watermark saved");
      onDone();
    } catch (e) {
      toast.error(
        e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : "Couldn't save.",
      );
    }
  }

  return (
    <>
      <div className="grid gap-6 lg:grid-cols-[15rem_minmax(0,1fr)]">
        <div className="space-y-5">
          <fieldset className="space-y-2">
            <legend className="text-ink text-sm font-medium">Show</legend>
            <div className="grid grid-cols-2 gap-2">
              {(["text", "logo"] as const).map((m) => (
                <label
                  key={m}
                  className={cn(
                    "border-line-strong bg-surface has-focus-visible:ring-burgundy flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-sm has-focus-visible:ring-2",
                    style.mode === m && "border-oxblood bg-champagne-subtle",
                  )}
                >
                  <input
                    type="radio"
                    name="wm-mode"
                    checked={style.mode === m}
                    onChange={() => set({ mode: m })}
                    className="accent-oxblood size-4"
                  />
                  {m === "text" ? "Text" : "Your logo"}
                </label>
              ))}
            </div>
            {style.mode === "logo" && noLogo ? (
              <p className="text-warning text-caption">
                No logo yet; photos show your studio name until you{" "}
                <Link href="/settings/studio" className="underline underline-offset-2">
                  upload one in Studio details
                </Link>
                . A PNG with a clear background looks best.
              </p>
            ) : null}
          </fieldset>
          {style.mode === "text" ? (
            <div className="space-y-1.5">
              <Label htmlFor="wm-text">Text</Label>
              <Input
                id="wm-text"
                maxLength={40}
                placeholder={data.studio_name}
                value={style.text ?? ""}
                onChange={(e) => set({ text: e.target.value || null })}
              />
            </div>
          ) : null}
          <Slider
            id="wm-size"
            label="Size"
            unit="% of the width"
            min={5}
            max={60}
            value={style.size}
            onChange={(v) => set({ size: v })}
          />
          <Slider
            id="wm-opacity"
            label="Strength"
            unit="%"
            min={10}
            max={100}
            value={style.opacity}
            onChange={(v) => set({ opacity: v })}
          />
          <Slider
            id="wm-margin"
            label="Space from the edge"
            unit="%"
            min={0}
            max={15}
            value={style.margin}
            onChange={(v) => set({ margin: v })}
          />
          <fieldset className="space-y-2">
            <legend className="text-ink text-sm font-medium">Position</legend>
            <div className="grid w-36 grid-cols-3 gap-1.5">
              {POSITIONS.map((p) => (
                <label
                  key={p.value}
                  title={p.label}
                  className={cn(
                    "border-line-strong bg-surface has-focus-visible:ring-burgundy flex aspect-square cursor-pointer items-center justify-center rounded-md border has-focus-visible:ring-2",
                    style.position === p.value && "border-oxblood bg-oxblood",
                  )}
                >
                  <input
                    type="radio"
                    name="wm-position"
                    aria-label={p.label}
                    checked={style.position === p.value}
                    onChange={() => set({ position: p.value })}
                    className="sr-only"
                  />
                  <span
                    aria-hidden
                    className={cn(
                      "size-2 rounded-full",
                      style.position === p.value ? "bg-paper" : "bg-line-strong",
                    )}
                  />
                </label>
              ))}
            </div>
          </fieldset>
        </div>

        <div className="min-w-0 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div
              className="bg-surface-sunken inline-flex rounded-lg p-1"
              role="group"
              aria-label="Preview shape"
            >
              {(["landscape", "portrait"] as const).map((s) => (
                <button
                  key={s}
                  type="button"
                  aria-pressed={shape === s}
                  onClick={() => setShape(s)}
                  className={cn(
                    "focus-visible:ring-burgundy rounded-md px-3 py-1.5 text-sm outline-none focus-visible:ring-2",
                    shape === s ? "bg-surface text-ink shadow-card font-medium" : "text-ink-soft",
                  )}
                >
                  {s === "landscape" ? "Landscape" : "Portrait"}
                </button>
              ))}
            </div>
            <label className="text-burgundy has-focus-visible:ring-burgundy inline-flex cursor-pointer items-center gap-1.5 rounded-md px-2 py-1.5 text-sm has-focus-visible:ring-2">
              <ImageUp className="size-4" aria-hidden />
              {photo ? "Try another photo" : "Try it on one of your photos"}
              <input
                type="file"
                accept="image/*"
                className="sr-only"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) setPhoto(URL.createObjectURL(file));
                }}
              />
            </label>
          </div>
          <Preview
            style={style}
            studioName={data.studio_name}
            logoUrl={data.logo_url}
            shape={shape}
            photo={photo}
          />
          <p className="text-ink-muted text-caption">
            The preview is close to the result; the photo you pick stays on this device. The watermark is
            drawn as photos are shown, so changing it updates every gallery.
          </p>
        </div>
      </div>
      <DialogFooter>
        <Button variant="outline" onClick={onDone}>
          Cancel
        </Button>
        <Button onClick={submit} state={save.status} disabled={save.isPending}>
          Save watermark
        </Button>
      </DialogFooter>
    </>
  );
}

function Slider({
  id,
  label,
  unit,
  min,
  max,
  value,
  onChange,
}: {
  id: string;
  label: string;
  unit: string;
  min: number;
  max: number;
  value: number;
  onChange: (v: number) => void;
}) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-2">
        <Label htmlFor={id}>{label}</Label>
        <span className="text-ink-soft text-caption tabular-nums">
          {value}
          {unit.startsWith("%") ? unit : ` ${unit}`}
        </span>
      </div>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="accent-oxblood w-full"
      />
    </div>
  );
}

/** Draws the watermark with the same rules as the image server: width, margin and position in %. */
function Preview({
  style,
  studioName,
  logoUrl,
  shape,
  photo,
  compact = false,
}: {
  style: Style;
  studioName: string;
  logoUrl: string | null;
  shape: "landscape" | "portrait";
  photo: string | null;
  /** A small thumbnail without the "Sample photo" label. */
  compact?: boolean;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const useLogo = style.mode === "logo" && logoUrl;
  const text = style.text || studioName;
  const markW = (size.w * style.size) / 100;
  const margin = (Math.min(size.w, size.h) * style.margin) / 100;
  const [row, col] = style.position === "center" ? ["center", "center"] : style.position.split("_");
  const place: React.CSSProperties = {
    position: "absolute",
    opacity: style.opacity / 100,
    ...(col === "left"
      ? { left: margin }
      : col === "right"
        ? { right: margin }
        : { left: "50%", translate: "-50% 0" }),
    ...(row === "top" ? { top: margin } : row === "bottom" ? { bottom: margin } : { top: "50%" }),
  };
  if (row === "center") place.translate = col === "center" ? "-50% -50%" : "0 -50%";

  return (
    <div
      ref={box}
      className={cn(
        "bg-ink-soft relative mx-auto w-full overflow-hidden rounded-lg",
        shape === "landscape" ? "aspect-[3/2]" : "aspect-[2/3] max-w-xs",
      )}
    >
      {photo ? (
        // eslint-disable-next-line @next/next/no-img-element -- a local object URL, never uploaded
        <img src={photo} alt="" className="absolute inset-0 size-full object-cover" />
      ) : compact ? (
        <span className="from-ink-soft to-ink absolute inset-0 bg-gradient-to-br" />
      ) : (
        <span className="text-paper/70 absolute inset-0 flex items-center justify-center text-sm">
          Sample photo
        </span>
      )}
      {size.w ? (
        useLogo ? (
          // eslint-disable-next-line @next/next/no-img-element -- signed logo URL
          <img
            src={logoUrl}
            alt=""
            style={{ ...place, width: markW, maxHeight: size.h / 2, objectFit: "contain" }}
          />
        ) : (
          <svg
            aria-hidden
            style={{ ...place, width: markW, overflow: "visible" }}
            viewBox={`0 0 ${text.length * 60} 100`}
            preserveAspectRatio="xMidYMid meet"
          >
            <text
              x="50%"
              y="78"
              textAnchor="middle"
              textLength={text.length * 60}
              lengthAdjust="spacingAndGlyphs"
              fontSize="100"
              fill="white"
              stroke="rgba(0,0,0,0.6)"
              strokeWidth="6"
              paintOrder="stroke"
            >
              {text}
            </text>
          </svg>
        )
      ) : null}
    </div>
  );
}
