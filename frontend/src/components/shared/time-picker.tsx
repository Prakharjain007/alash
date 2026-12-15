"use client";

import { Clock } from "lucide-react";
import type React from "react";
import { useEffect, useRef, useState } from "react";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { cn } from "@/lib/utils";

const HOURS = [12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];
const MINUTES = Array.from({ length: 12 }, (_, i) => String(i * 5).padStart(2, "0"));

/** "17:30" → { hour: 5, minute: "30", half: "pm" }. */
function split(value: string): { hour: number; minute: string; half: "am" | "pm" } | null {
  const m = /^(\d{2}):(\d{2})/.exec(value);
  if (!m) return null;
  const h = Number(m[1]);
  return { hour: h % 12 === 0 ? 12 : h % 12, minute: m[2], half: h < 12 ? "am" : "pm" };
}

function join(hour: number, minute: string, half: "am" | "pm"): string {
  const h = (hour % 12) + (half === "pm" ? 12 : 0);
  return `${String(h).padStart(2, "0")}:${minute}`;
}

/** Without a chosen half, 7–11 read as morning and 12–6 as afternoon or evening, like typing does. */
function guessHalf(hour: number): "am" | "pm" {
  return hour >= 7 && hour <= 11 ? "am" : "pm";
}

function Column({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex min-w-0 flex-1 flex-col">
      <p className="text-ink-muted text-caption px-1 pb-1 text-center font-medium">{label}</p>
      <div role="listbox" aria-label={label} className="max-h-56 space-y-0.5 overflow-y-auto pr-0.5">
        {children}
      </div>
    </div>
  );
}

function Option({
  selected,
  onPick,
  children,
}: {
  selected: boolean;
  onPick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      role="option"
      aria-selected={selected}
      data-selected={selected || undefined}
      onClick={onPick}
      className={cn(
        "focus-visible:ring-burgundy w-full rounded-md px-2 py-1.5 text-center text-sm tabular-nums outline-none focus-visible:ring-2",
        selected
          ? "bg-primary text-paper shadow-cta font-semibold"
          : "text-ink hover:bg-champagne-subtle focus-visible:bg-champagne-subtle",
      )}
    >
      {children}
    </button>
  );
}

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

  const parts = split(current);

  // Open with the chosen hour and minute in view, and focus on the hour.
  useEffect(() => {
    if (!open) return;
    const frame = requestAnimationFrame(() => {
      listRef.current?.querySelectorAll<HTMLElement>("[data-selected]").forEach((el) => {
        el.scrollIntoView({ block: "center" });
      });
      const first =
        listRef.current?.querySelector<HTMLElement>("[data-selected]") ??
        listRef.current?.querySelector<HTMLElement>("[role=option]");
      first?.focus({ preventScroll: true });
    });
    return () => cancelAnimationFrame(frame);
  }, [open]);

  function set(next: string, close = false) {
    onChange(next);
    setDraft(null);
    if (close) setOpen(false);
  }
  const pickHour = (hour: number) => set(join(hour, parts?.minute ?? "00", parts?.half ?? guessHalf(hour)));
  // A minute completes the time, so the list closes.
  const pickMinute = (minute: string) => set(join(parts?.hour ?? 10, minute, parts?.half ?? "am"), true);
  const pickHalf = (half: "am" | "pm") => set(join(parts?.hour ?? 10, parts?.minute ?? "00", half));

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
        <PopoverContent align="end" className="w-64 p-2">
          <div ref={listRef} className="flex gap-1.5">
            <Column label="Hour">
              {HOURS.map((h) => (
                <Option key={h} selected={parts?.hour === h} onPick={() => pickHour(h)}>
                  {h}
                </Option>
              ))}
            </Column>
            <Column label="Minute">
              {MINUTES.map((m) => (
                <Option key={m} selected={parts?.minute === m} onPick={() => pickMinute(m)}>
                  {m}
                </Option>
              ))}
            </Column>
            <Column label="am / pm">
              {(["am", "pm"] as const).map((half) => (
                <Option key={half} selected={parts?.half === half} onPick={() => pickHalf(half)}>
                  {half}
                </Option>
              ))}
            </Column>
          </div>
          <div className="border-line mt-2 flex items-center justify-between gap-2 border-t pt-2">
            <p className="text-ink-muted text-caption tabular-nums">
              {current ? formatTime(current) : "No time"}
            </p>
            {current ? (
              <button
                type="button"
                onClick={() => set("", true)}
                className="text-burgundy hover:bg-champagne-subtle rounded-md px-2 py-1 text-sm font-medium"
              >
                Clear time
              </button>
            ) : null}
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
