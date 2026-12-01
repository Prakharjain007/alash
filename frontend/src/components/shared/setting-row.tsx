"use client";

import { useId, type ReactNode } from "react";

import { Switch } from "@/components/ui/switch";

/**
 * One setting that saves the moment it changes: its name, a line saying what it does, and a switch on
 * the right. Clicking the name also flips the switch.
 */
export function SettingSwitch({
  label,
  help,
  checked,
  disabled,
  onChange,
}: {
  label: string;
  help?: ReactNode;
  checked: boolean;
  disabled?: boolean;
  onChange: (value: boolean) => void;
}) {
  const id = useId();
  return (
    <div className="flex items-start justify-between gap-4">
      <div className="min-w-0">
        <label id={`${id}-label`} htmlFor={id} className="text-ink block text-sm font-medium">
          {label}
        </label>
        {help ? (
          <p id={`${id}-help`} className="text-ink-muted text-caption mt-0.5">
            {help}
          </p>
        ) : null}
      </div>
      <Switch
        id={id}
        checked={checked}
        disabled={disabled}
        aria-labelledby={`${id}-label`}
        aria-describedby={help ? `${id}-help` : undefined}
        onCheckedChange={(v) => onChange(v)}
      />
    </div>
  );
}
