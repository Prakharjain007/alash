"use client";

import { Clock } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { cn } from "@/lib/utils";

/** Every quarter hour of the day, as "HH:MM". */
const SLOTS = Array.from({ length: 96 }, (_, i) => {
  const h = Math.floor(i / 4);
  const m = (i % 4) * 15;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
});

/** "17:30" → "5:30 pm". */
export function formatTime(value: string | null | undefined): string {
  const match = /^(\d{2}):(\d{2})/.exec(value ?? "");
  if (!match) return "";
  const h = Number(match[1]);
  const suffix = h < 12 ? "am" : "pm";
  return `${h % 12 === 0 ? 12 : h % 12}:${match[2]} ${suffix}`;
}

/**
 * Reads a typed time: "17:30", "1730", "5:30 pm", "5.30pm", "5 pm", "530pm". Without am/pm, 1 to 6
 * is read as afternoon/evening (studios rarely start a function at 3 at night). Returns "HH:MM" or
 * undefined when unreadable.
 */
export function parseTypedTime(text: string): string | undefined {
  const t = text.trim().toLowerCase().replace(/\s+/g, "");
  if (!t) return undefined;
  const m = /^(\d{1,2})(?:[:.]?(\d{2}))?(am|pm|a|p)?$/.exec(t);
  if (!m) return undefined;
  let h = Number(m[1]);
  const min = m[2] ? Number(m[2]) : 0;
  const half = m[3]?.[0];
  if (min > 59) return undefined;
  if (half) {
    if (h < 1 || h > 12) return undefined;
    if (half === "p" && h !== 12) h += 12;
    if (half === "a" && h === 12) h = 0;
  } else {
    if (h > 23) return undefined;
    if (h >= 1 && h <= 6 && !m[1].startsWith("0")) h += 12;
  }
  return `${String(h).padStart(2, "0")}:${String(min).padStart(2, "0")}`;
}

/**
 * Time field: type a time ("5:30 pm", "17:30") or pick one from a quarter-hour list. The form value
 * is "HH:MM" (24-hour) or "" when empty; the field shows it as "5:30 pm".
 * Use with React Hook Form through <Controller>.
 */
export function TimePicker({
  id,
  value,
  onChange,
  onBlur,
  placeholder = "Not set",
  invalid,
  disabled,
  className,
  "aria-label": ariaLabel,
  "aria-describedby": describedBy,
}: {
  id?: string;
  value: string | null | undefined;
  onChange: (value: string) => void;
  onBlur?: () => void;
  placeholder?: string;
  invalid?: boolean;
  disabled?: boolean;
  className?: string;
  "aria-label"?: string;
  "aria-describedby"?: string;
}) {
  const current = value ? value.slice(0, 5) : "";
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<string | null>(null); // text while the person is typing
  const shown = draft ?? formatTime(current);
  const [typing, setTyping] = useState(false);
  // Half-typed text ("5:") is fine while typing; it is only a problem once the person moves on.
  const problem = !typing && draft && !parseTypedTime(draft) ? "Type a time like 5:30 pm or 17:30." : null;
  const listRef = useRef<HTMLDivElement>(null);

  // Open the list scrolled to the chosen time (or mid-morning), not at midnight.
  useEffect(() => {
    if (!open) return;
    const frame = requestAnimationFrame(() => {
      const target = current ? (SLOTS.find((s) => s >= current) ?? SLOTS[SLOTS.length - 1]) : "10:00";
      const el = listRef.current?.querySelector<HTMLElement>(`[data-time="${target}"]`);
      el?.scrollIntoView({ block: "center" });
      el?.focus({ preventScroll: true });
    });
    return () => cancelAnimationFrame(frame);
  }, [open, current]);

  function pick(slot: string) {
    onChange(slot);
    setDraft(null);
    setOpen(false);
  }

  return (
    <div className={cn("relative", className)}>
      <input
        id={id}
        type="text"
        autoComplete="off"
        data-slot="input"
        value={shown}
        placeholder={placeholder}
        title="Type a time like 5:30 pm, or pick one from the list"
        disabled={disabled}
        aria-label={ariaLabel}
        aria-invalid={invalid || Boolean(problem) || undefined}
        aria-describedby={describedBy}
        maxLength={10}
        onChange={(e) => {
          const text = e.target.value;
          setDraft(text);
          if (!text.trim()) onChange("");
          else {
            const parsed = parseTypedTime(text);
            if (parsed) onChange(parsed);
          }
        }}
        onFocus={() => setTyping(true)}
        onBlur={() => {
          // Keep wrong text on screen with its message; a good time shows formatted.
          setTyping(false);
          if (!draft || parseTypedTime(draft)) setDraft(null);
          onBlur?.();
        }}
        className="border-input bg-surface text-ink placeholder:text-ink-muted focus-visible:border-burgundy aria-invalid:border-danger h-10 w-full rounded-lg border pr-10 pl-3 text-sm outline-none disabled:opacity-50"
      />
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger
          disabled={disabled}
          aria-label="Show times"
          className="text-ink-soft hover:text-ink hover:bg-surface-sunken absolute inset-y-0 right-1 my-auto flex size-8 items-center justify-center rounded-md"
        >
          <Clock className="size-4" aria-hidden />
        </PopoverTrigger>
        <PopoverContent align="end" className="w-40 p-1">
          <div ref={listRef} role="listbox" aria-label="Times" className="max-h-64 overflow-y-auto">
            {current ? (
              <button
                type="button"
                onClick={() => pick("")}
                className="text-ink-soft hover:bg-surface-sunken focus-visible:bg-surface-sunken w-full rounded-md px-3 py-1.5 text-left text-sm outline-none"
              >
                Clear time
              </button>
            ) : null}
            {SLOTS.map((slot) => {
              const selected = slot === current;
              return (
                <button
                  key={slot}
                  type="button"
                  role="option"
                  aria-selected={selected}
                  data-time={slot}
                  onClick={() => pick(slot)}
                  className={cn(
                    "w-full rounded-md px-3 py-1.5 text-left text-sm tabular-nums outline-none",
                    selected
                      ? "bg-oxblood text-surface"
                      : "text-ink hover:bg-champagne-subtle focus-visible:bg-champagne-subtle",
                  )}
                >
                  {formatTime(slot)}
                </button>
              );
            })}
          </div>
        </PopoverContent>
      </Popover>
      {problem ? (
        <p className="text-danger text-caption mt-1" role="status">
          {problem}
        </p>
      ) : null}
    </div>
  );
}
