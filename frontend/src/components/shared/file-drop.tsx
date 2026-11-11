"use client";

import { Upload } from "lucide-react";
import { useId, useRef, useState } from "react";

import { cn } from "@/lib/utils";

/**
 * A drop zone that is also a normal file button: drag a file onto it on a computer, or tap it to
 * choose one on a phone. Keyboard: Tab to it, Enter or Space opens the file chooser.
 */
export function FileDrop({
  accept,
  label,
  hint,
  onFile,
  disabled = false,
  busy = false,
  className,
}: {
  accept: string;
  label: string;
  hint?: string;
  onFile: (file: File) => void;
  disabled?: boolean;
  busy?: boolean;
  className?: string;
}) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const off = disabled || busy;
  return (
    <div
      role="button"
      tabIndex={off ? -1 : 0}
      aria-disabled={off}
      aria-describedby={hint ? `${id}-hint` : undefined}
      onClick={() => !off && input.current?.click()}
      onKeyDown={(e) => {
        if (!off && (e.key === "Enter" || e.key === " ")) {
          e.preventDefault();
          input.current?.click();
        }
      }}
      onDragOver={(e) => {
        if (off) return;
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        const file = e.dataTransfer.files?.[0];
        if (file && !off) onFile(file);
      }}
      className={cn(
        "border-line-strong bg-surface hover:bg-paper flex cursor-pointer flex-col items-center justify-center gap-1.5 rounded-xl border border-dashed px-4 py-6 text-center transition-colors",
        over && "border-burgundy bg-champagne-subtle",
        off && "cursor-not-allowed opacity-60",
        className,
      )}
    >
      <Upload className="text-burgundy size-5" aria-hidden />
      <span className="text-ink text-sm font-medium">{busy ? "Uploading…" : label}</span>
      {hint ? (
        <span id={`${id}-hint`} className="text-ink-muted text-caption">
          {hint}
        </span>
      ) : null}
      <input
        ref={input}
        id={id}
        type="file"
        accept={accept}
        className="sr-only"
        tabIndex={-1}
        aria-label={label}
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (file) onFile(file);
        }}
      />
    </div>
  );
}
