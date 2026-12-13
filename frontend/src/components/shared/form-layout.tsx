import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * Long forms are split into FormSections, each its own card: heading + one-line purpose on the left
 * (top on mobile), fields on the right. Keep each section to one topic (contact, money, schedule…).
 */
export function FormSection({
  title,
  description,
  children,
  className,
}: {
  title: string;
  description?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <fieldset
      className={cn(
        "bg-surface border-line shadow-card grid gap-5 rounded-2xl border p-5 sm:p-6 md:grid-cols-[13rem_minmax(0,1fr)] md:gap-8",
        className,
      )}
    >
      <div>
        <legend className="text-ink text-subsection font-semibold">{title}</legend>
        {description ? <p className="text-ink-soft mt-1 text-sm">{description}</p> : null}
      </div>
      <div className="min-w-0 space-y-4">{children}</div>
    </fieldset>
  );
}

/** Stacks FormSection cards. */
export function FormSections({ children }: { children: ReactNode }) {
  return <div className="space-y-4">{children}</div>;
}

/** Submit row: secondary actions first, primary last, aligned right. */
export function FormActions({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div
      data-slot="form-actions"
      className={cn("flex flex-wrap items-center justify-end gap-2 pt-2", className)}
    >
      {children}
    </div>
  );
}

/** Label + control + hint/error, stacked. Adds the required marker. */
export function Field({
  label,
  htmlFor,
  required,
  hint,
  error,
  children,
  className,
}: {
  label: ReactNode;
  htmlFor: string;
  required?: boolean;
  hint?: ReactNode;
  error?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div data-field className={cn("space-y-1.5", className)}>
      {/* The asterisk is CSS-generated so the label's text stays exactly the field name. */}
      <label
        htmlFor={htmlFor}
        className={cn(
          "text-ink block text-sm font-medium",
          required && "after:text-danger after:ml-0.5 after:content-['*']",
        )}
      >
        {label}
      </label>
      {children}
      {error ? (
        <p id={`${htmlFor}-error`} className="text-danger text-sm">
          {error}
        </p>
      ) : hint ? (
        <p id={`${htmlFor}-hint`} className="text-ink-muted text-caption">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
