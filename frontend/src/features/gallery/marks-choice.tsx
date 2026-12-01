"use client";

import { Heart, Star, Trash2 } from "lucide-react";

import type { S } from "@/features/studio-data";
import { cn } from "@/lib/utils";

type Mode = S["SelectionMarks"];

const MODES: { value: Mode; label: string; marks: ("selected" | "important" | "removed")[] }[] = [
  { value: "all", label: "Selected, Important and Remove", marks: ["selected", "important", "removed"] },
  { value: "selected_removed", label: "Selected and Remove", marks: ["selected", "removed"] },
  { value: "selected_important", label: "Selected and Important", marks: ["selected", "important"] },
  { value: "selected", label: "Selected only", marks: ["selected"] },
];

const ICON = { selected: Heart, important: Star, removed: Trash2 };

export function marksLabel(mode: Mode) {
  return MODES.find((m) => m.value === mode)?.label ?? MODES[0].label;
}

/**
 * Which choice buttons the family gets, as four cards that show the buttons themselves. Saves the
 * moment one is picked.
 */
export function MarksChoice({
  name,
  value,
  onChange,
  disabled,
}: {
  name: string;
  value: Mode;
  onChange: (mode: Mode) => void;
  disabled?: boolean;
}) {
  return (
    <fieldset className="space-y-2" disabled={disabled}>
      <legend className="text-ink text-sm font-medium">Buttons the family gets</legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {MODES.map((m) => {
          const on = value === m.value;
          return (
            <label
              key={m.value}
              className={cn(
                "border-line-strong bg-surface has-focus-visible:ring-burgundy flex cursor-pointer items-start gap-3 rounded-lg border p-3 has-focus-visible:ring-2",
                on && "border-oxblood bg-champagne-subtle",
              )}
            >
              <input
                type="radio"
                name={name}
                value={m.value}
                checked={on}
                onChange={() => onChange(m.value)}
                className="accent-oxblood mt-0.5 size-4 shrink-0"
              />
              <span className="min-w-0 space-y-2">
                <span className="text-ink block text-sm font-medium">{m.label}</span>
                <span aria-hidden className="flex gap-1.5">
                  {m.marks.map((k) => {
                    const Icon = ICON[k];
                    return (
                      <span
                        key={k}
                        className="border-line bg-paper text-ink-soft flex size-7 items-center justify-center rounded-md border"
                      >
                        <Icon className="size-3.5" />
                      </span>
                    );
                  })}
                </span>
              </span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
