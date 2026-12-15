"use client";

import { format, isAfter, isBefore, isSameDay, isValid, parse, parseISO, startOfDay } from "date-fns";
import { CalendarDays } from "lucide-react";
import { useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { TimePicker } from "@/components/shared/time-picker";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { cn } from "@/lib/utils";

const DISPLAY = "d MMM yyyy";
const TYPED_FORMATS = [
  "yyyy-MM-dd",
  "d/M/yyyy",
  "d-M-yyyy",
  "d MMM yyyy",
  "d MMMM yyyy",
  "d.M.yyyy",
  "ddMMyyyy",
];
/** How dates are typed everywhere (Indian day-first order). */
export const DATE_FORMAT_HINT = "DD/MM/YYYY";

/**
 * Shapes what is typed or pasted into DD/MM/YYYY: only digits are kept (8 at most) and the slashes
 * come by themselves, so "14012027" reads "14/01/2027". A full ISO date or a written one
 * ("12 Dec 2026") is left as it is, to be read as a whole.
 */
export function maskDate(next: string, previous: string): string {
  if (/[a-z]/i.test(next) || /^\d{4}-/.test(next)) return next;
  const digits = next.replace(/\D/g, "").slice(0, 8);
  const growing = next.length > previous.length;
  let out = digits.slice(0, 2);
  if (digits.length > 2 || (growing && digits.length === 2)) out += "/";
  if (digits.length > 2) out += digits.slice(2, 4);
  if (digits.length > 4 || (growing && digits.length === 4)) out += "/";
  if (digits.length > 4) out += digits.slice(4);
  return out;
}

/** What is wrong with a half- or fully-typed DD/MM/YYYY, or null when it's fine so far. */
export function dateProblem(text: string): string | null {
  const t = text.trim();
  if (!t) return null;
  if (/^\d{1,2}(\/\d{0,2}(\/\d{0,4})?)?$/.test(t)) {
    const [dd, mm, yyyy] = t.split("/");
    if (dd.length === 2 && (Number(dd) < 1 || Number(dd) > 31)) return "The day must be 01 to 31.";
    if (mm && mm.length === 2 && (Number(mm) < 1 || Number(mm) > 12)) return "The month must be 01 to 12.";
    if (yyyy && yyyy.length === 4 && !parseTypedDate(t)) return "That date doesn't exist.";
    return null;
  }
  return parseTypedDate(t) ? null : `Type it as ${DATE_FORMAT_HINT}, e.g. 14/01/2027.`;
}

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
  name,
  value,
  onChange,
  onBlur,
  placeholder,
  invalid,
  disabled,
  className,
  fromDate,
  toDate: lastDate,
  unavailable,
  numeric = false,
  renderCalendar,
  size = "default",
  "aria-describedby": describedBy,
  "aria-label": ariaLabel,
}: {
  id: string;
  /** Accessible name when there is no visible <Label>. */
  "aria-label"?: string;
  /** Posts the ISO date under this name in a plain (uncontrolled) form. */
  name?: string;
  value: string | null | undefined;
  onChange: (iso: string) => void;
  onBlur?: () => void;
  /** Text for an empty field, e.g. "To be decided"; the DD/MM/YYYY format is always added. */
  placeholder?: string;
  invalid?: boolean;
  disabled?: boolean;
  className?: string;
  /** Earliest selectable day in the calendar (typing is still validated by the form). */
  fromDate?: Date;
  /** Latest selectable day in the calendar, e.g. today for "paid on". */
  toDate?: Date;
  /** Days that can't be picked in the calendar (yyyy-MM-dd), e.g. dates a studio is already booked. */
  unavailable?: string[];
  /** Use a digit-only date field and expose incomplete text to the form validator. */
  numeric?: boolean;
  renderCalendar?: (selected: Date | undefined, select: (date: Date) => void) => ReactNode;
  /** "lg" is the 44px field used on public phone pages. */
  size?: "default" | "lg";
  "aria-describedby"?: string;
}) {
  const selected = toDate(numeric && !/^\d{4}-\d{2}-\d{2}$/.test(value ?? "") ? undefined : value);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<string | null>(null); // text while the person is typing
  const shown = draft ?? (selected ? format(selected, numeric ? "dd/MM/yyyy" : DISPLAY) : "");
  const problem = draft ? dateProblem(draft) : null;

  function commitText(text: string) {
    if (!text.trim()) return onChange("");
    const d = parseTypedDate(text);
    if (d) onChange(format(d, "yyyy-MM-dd"));
    else if (numeric) onChange(text);
  }

  const today = startOfDay(new Date());
  const todayAllowed =
    !(fromDate && isBefore(today, startOfDay(fromDate))) &&
    !(lastDate && isAfter(today, startOfDay(lastDate))) &&
    !(unavailable ?? []).some((d) => {
      const day = toDate(d);
      return day ? isSameDay(day, today) : false;
    });

  function clear() {
    onChange("");
    setDraft(null);
    setOpen(false);
  }

  function selectDate(date: Date) {
    onChange(format(date, "yyyy-MM-dd"));
    setDraft(null);
    setOpen(false);
  }

  return (
    <div className={cn("relative", className)}>
      {name ? (
        <input type="hidden" name={name} value={selected ? format(selected, "yyyy-MM-dd") : ""} />
      ) : null}
      <input
        id={id}
        type="text"
        inputMode="numeric"
        autoComplete="off"
        data-slot="input"
        value={shown}
        placeholder={placeholder ? `${placeholder}, ${DATE_FORMAT_HINT}` : DATE_FORMAT_HINT}
        title={`Type the date as ${DATE_FORMAT_HINT}, or pick it from the calendar`}
        aria-label={ariaLabel}
        disabled={disabled}
        aria-invalid={invalid || Boolean(problem) || undefined}
        maxLength={20}
        aria-describedby={describedBy}
        onChange={(e) => {
          const text = maskDate(
            numeric ? e.target.value.replace(/[^0-9/.-]/g, "") : e.target.value,
            draft ?? shown,
          );
          setDraft(text);
          commitText(text);
        }}
        onBlur={() => {
          // Keep half-typed or wrong text on screen with its message; a good date shows formatted.
          if (!draft || parseTypedDate(draft)) setDraft(null);
          onBlur?.();
        }}
        className={cn(
          "border-input bg-surface text-ink placeholder:text-ink-muted focus-visible:border-burgundy aria-invalid:border-danger w-full rounded-lg border pr-10 pl-3 text-sm outline-none disabled:opacity-50",
          size === "lg" ? "h-11" : "h-10",
        )}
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
          {renderCalendar ? (
            renderCalendar(selected, selectDate)
          ) : (
            <>
              <Calendar
                mode="single"
                captionLayout="dropdown"
                startMonth={new Date(2000, 0)}
                endMonth={lastDate ?? new Date(new Date().getFullYear() + 5, 11)}
                selected={selected}
                defaultMonth={selected ?? fromDate}
                disabled={[
                  ...(fromDate ? [{ before: fromDate }] : []),
                  ...(lastDate ? [{ after: lastDate }] : []),
                  ...(unavailable ?? []).map((d) => toDate(d)).filter((d): d is Date => Boolean(d)),
                ]}
                onSelect={(d) => {
                  if (d) selectDate(d);
                }}
                autoFocus
              />
              <div className="border-line flex items-center justify-between gap-2 border-t px-2 pt-2 pb-1">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={!todayAllowed}
                  onClick={() => selectDate(today)}
                >
                  Today
                </Button>
                {selected ? (
                  <Button type="button" variant="ghost" size="sm" onClick={clear}>
                    Clear
                  </Button>
                ) : null}
              </div>
            </>
          )}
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

/**
 * Date and time together: the same date field (DD/MM/YYYY or the calendar) beside a time box.
 * The value is "yyyy-MM-ddTHH:mm" (local), or "" when empty, like a datetime-local input.
 */
export function DateTimePicker({
  id,
  value,
  onChange,
  timeLabel,
  placeholder,
  "aria-label": ariaLabel,
}: {
  id: string;
  value: string;
  onChange: (local: string) => void;
  /** Accessible name of the date box when there is no visible <Label>. */
  "aria-label"?: string;
  /** Accessible name of the time box, e.g. "Selection closes at". */
  timeLabel: string;
  placeholder?: string;
}) {
  const [day, time] = value ? value.split("T") : ["", ""];
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_8.5rem] gap-2">
      <DatePicker
        id={id}
        value={day}
        aria-label={ariaLabel}
        placeholder={placeholder}
        onChange={(d) => onChange(d ? `${d}T${time || "18:00"}` : "")}
      />
      <TimePicker
        aria-label={timeLabel}
        value={time ?? ""}
        disabled={!day}
        onChange={(t) => onChange(day ? `${day}T${t || "18:00"}` : "")}
      />
    </div>
  );
}
