"use client";

import { Camera, ImageUp, X } from "lucide-react";
import { useId, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** Shrinks a photo to a JPEG of at most 1600px and returns it as base64 (no data: prefix). */
export async function imageBase64(file: File): Promise<string> {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const url = canvas.toDataURL("image/jpeg", 0.82);
  return url.slice(url.indexOf(",") + 1);
}

/**
 * Proof of a payment: a screenshot from the gallery or files, or a photo taken with the camera
 * (UPI screen, cheque, bank slip). Holds base64 JPEG; shows a thumbnail with a remove button.
 */
export function ProofPicker({
  value,
  onChange,
  label = "Proof of payment",
  hint = "A UPI screenshot, cheque or bank slip. Optional.",
  disabled,
  className,
}: {
  value: string | null;
  onChange: (value: string | null) => void;
  label?: string;
  hint?: string;
  disabled?: boolean;
  className?: string;
}) {
  const id = useId();
  const files = useRef<HTMLInputElement>(null);
  const camera = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [reading, setReading] = useState(false);

  async function pick(file: File | undefined) {
    if (!file) return;
    setError(null);
    if (!file.type.startsWith("image/")) return setError("Choose a photo or screenshot.");
    setReading(true);
    try {
      onChange(await imageBase64(file));
    } catch {
      setError("Couldn't read that image. Try a PNG or JPEG.");
    } finally {
      setReading(false);
    }
  }

  return (
    <div role="group" aria-labelledby={`${id}-label`} className={cn("space-y-2", className)}>
      <p id={`${id}-label`} className="text-ink text-sm font-medium">
        {label}
      </p>
      {value ? (
        <div className="border-line bg-surface-sunken relative inline-flex rounded-xl border p-1.5">
          {/* eslint-disable-next-line @next/next/no-img-element -- a local data URL, not a remote image */}
          <img
            src={`data:image/jpeg;base64,${value}`}
            alt="Attached proof of payment"
            className="max-h-40 w-auto rounded-lg object-contain"
          />
          <Button
            type="button"
            size="icon-sm"
            variant="outline"
            aria-label="Remove proof"
            className="absolute -top-2 -right-2 rounded-full"
            onClick={() => onChange(null)}
            disabled={disabled}
          >
            <X aria-hidden />
          </Button>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => files.current?.click()}
            disabled={disabled || reading}
          >
            <ImageUp aria-hidden />
            {reading ? "Reading…" : "Upload screenshot"}
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={() => camera.current?.click()}
            disabled={disabled || reading}
          >
            <Camera aria-hidden />
            Take photo
          </Button>
        </div>
      )}
      <input
        ref={files}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        className="sr-only"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => {
          void pick(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
      <input
        ref={camera}
        type="file"
        accept="image/*"
        capture="environment"
        className="sr-only"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => {
          void pick(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
      {error ? (
        <p role="alert" className="text-danger text-caption">
          {error}
        </p>
      ) : (
        <p className="text-ink-muted text-caption">{hint}</p>
      )}
    </div>
  );
}
