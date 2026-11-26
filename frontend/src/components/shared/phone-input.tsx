"use client";

import type { ComponentProps } from "react";

import { useRegion } from "@/lib/region";
import { cn } from "@/lib/utils";

/**
 * Mobile number field: the studio's country code (+91, or +1 for US pilot studios) and 10 digits.
 * Non-digits are dropped as you type and the field stops at 10, so the value is always ready for the
 * `mobile` rule in lib/phone.ts. Works with React Hook Form's register() or as a controlled input.
 */
export function PhoneInput({ className, onChange, ...props }: Omit<ComponentProps<"input">, "type">) {
  const region = useRegion();
  const code = region.dialCode.slice(1); // "91" or "1"
  return (
    <div className={cn("relative", className)}>
      <span
        aria-hidden
        className="text-ink-soft pointer-events-none absolute inset-y-0 left-3 flex items-center text-sm"
      >
        {region.dialCode}
      </span>
      <input
        type="tel"
        inputMode="numeric"
        autoComplete="tel-national"
        placeholder={region.mobilePlaceholder}
        data-slot="input"
        {...props}
        onChange={(e) => {
          let digits = e.target.value.replace(/\D/g, "");
          // Pasted "+91 98123 45678", "+1 415 555 0123" or "098123 45678": keep the 10 local digits.
          if (digits.length > 10 && digits.startsWith(code)) digits = digits.slice(code.length);
          if (digits.length > 10 && digits.startsWith("0")) digits = digits.slice(1);
          digits = digits.slice(0, 10);
          if (digits !== e.target.value) e.target.value = digits;
          onChange?.(e);
        }}
        className="border-input bg-surface text-ink placeholder:text-ink-muted focus-visible:border-burgundy aria-invalid:border-danger h-10 w-full rounded-lg border pr-3 pl-12 text-sm tabular-nums outline-none disabled:opacity-50"
      />
    </div>
  );
}
