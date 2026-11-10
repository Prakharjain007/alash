"use client";

import { format, isValid, parse, parseISO } from "date-fns";
import { CalendarDays } from "lucide-react";
import { useState } from "react";

import { Calendar } from "@/components/ui/calendar";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { cn } from "@/lib/utils";

const DISPLAY = "d MMM yyyy";
const TYPED_FORMATS = ["yyyy-MM-dd", "d/M/yyyy", "d-M-yyyy", "d MMM yyyy", "d MMMM yyyy", "d.M.yyyy"];

function toDate(iso: string | null | undefined): Date | undefined {
  if (!iso) return undefined;
  const d = parseISO(iso);
  return isValid(d) ? d : undefined;
}

/** Reads what a person typed ("12/12/2026", "2026-12-12", "12 Dec 2026"); undefined when unreadable. */
export function parseTypedDate(text: string): Date | undefined {
  const t = text.trim();
  if (!t) return undefined;
  for (const f of TYPED_FORMATS) {
    const d = parse(t, f, new Date());
    if (isValid(d) && d.getFullYear() > 1900) return d;
  }
  return undefined;
}

/**
 * Date field: type a date or pick it from the calendar. The form value is an ISO date
 * ("2026-12-12") or "" when empty; the field shows it as "12 Dec 2026".
 * Use with React Hook Form through <Controller>.
 */
export function DatePicker({
  id,
  value,
  onChange,
  onBlur,
  placeholder = "Pick a date",
  invalid,
  disabled,
  className,
  fromDate,
  "aria-describedby": describedBy,
}: {
  id: string;
  value: string | null | undefined;
  onChange: (iso: string) => void;
  onBlur?: () => void;
  placeholder?: string;
  invalid?: boolean;
  disabled?: boolean;
  className?: string;
  /** Earliest selectable day in the calendar (typing is still validated by the form). */
  fromDate?: Date;
  "aria-describedby"?: string;
}) {
  const selected = toDate(value);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<string | null>(null); // text while the person is typing
  const shown = draft ?? (selected ? format(selected, DISPLAY) : "");

  function commitText(text: string) {
    if (!text.trim()) return onChange("");
    const d = parseTypedDate(text);
    if (d) onChange(format(d, "yyyy-MM-dd"));
  }

  return (
    <div className={cn("relative", className)}>
      <input
        id={id}
        type="text"
        inputMode="numeric"
        autoComplete="off"
        data-slot="input"
        value={shown}
        placeholder={placeholder}
        disabled={disabled}
        aria-invalid={invalid || undefined}
        aria-describedby={describedBy}
        onChange={(e) => {
          setDraft(e.target.value);
          commitText(e.target.value);
        }}
        onBlur={() => {
          setDraft(null);
          onBlur?.();
        }}
        className="border-input bg-surface text-ink placeholder:text-ink-muted focus-visible:border-burgundy aria-invalid:border-danger h-10 w-full rounded-lg border pr-10 pl-3 text-sm outline-none disabled:opacity-50"
      />
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger
          disabled={disabled}
          aria-label="Choose date from calendar"
          className="text-ink-soft hover:text-ink hover:bg-surface-sunken absolute inset-y-0 right-1 my-auto flex size-8 items-center justify-center rounded-md"
        >
          <CalendarDays className="size-4" aria-hidden />
        </PopoverTrigger>
        <PopoverContent align="end" className="w-auto p-1">
          <Calendar
            mode="single"
            selected={selected}
            defaultMonth={selected ?? fromDate}
            disabled={fromDate ? { before: fromDate } : undefined}
            onSelect={(d) => {
              if (d) onChange(format(d, "yyyy-MM-dd"));
              setDraft(null);
              setOpen(false);
            }}
            autoFocus
          />
        </PopoverContent>
      </Popover>
    </div>
  );
}
