"use client";

import { useState } from "react";

import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";

const OTHER = "__other__";

/**
 * A dropdown of ready-made choices plus "Other…", which opens a text box for anything not listed.
 * The value is always plain text (the chosen option or what was typed), so existing data that isn't
 * in the list still shows, under "Other". Use with React Hook Form through <Controller>.
 */
export function ChoiceSelect({
  id,
  value,
  onChange,
  onBlur,
  options,
  placeholder = "Choose…",
  otherLabel = "Other…",
  otherPlaceholder = "Type it",
  invalid,
  disabled,
}: {
  id: string;
  value: string | null | undefined;
  onChange: (value: string) => void;
  onBlur?: () => void;
  options: readonly string[];
  /** Text of the empty option; pass "" to hide it (a choice is required). */
  placeholder?: string;
  otherLabel?: string;
  otherPlaceholder?: string;
  invalid?: boolean;
  disabled?: boolean;
}) {
  const current = value ?? "";
  const listed = options.includes(current);
  const [typing, setTyping] = useState(!listed && current !== "");
  const custom = typing || (!listed && current !== "");

  return (
    <div className="relative space-y-2">
      <NativeSelect
        id={id}
        value={custom ? OTHER : current}
        disabled={disabled}
        aria-invalid={invalid || undefined}
        onBlur={onBlur}
        onChange={(e) => {
          if (e.target.value === OTHER) {
            setTyping(true);
            onChange(listed ? "" : current);
          } else {
            setTyping(false);
            onChange(e.target.value);
          }
        }}
      >
        {placeholder ? <option value="">{placeholder}</option> : null}
        {options.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
        <option value={OTHER}>{otherLabel}</option>
      </NativeSelect>
      {custom ? (
        <Input
          aria-label="Other: type it"
          value={current}
          placeholder={otherPlaceholder}
          disabled={disabled}
          aria-invalid={invalid || undefined}
          onChange={(e) => onChange(e.target.value)}
          onBlur={onBlur}
          autoFocus={typing && current === ""}
        />
      ) : null}
    </div>
  );
}
