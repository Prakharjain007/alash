"use client";

import { useEffect, useRef } from "react";
import type { FieldValues, UseFormReturn } from "react-hook-form";

/** Unsaved typing from modals closed by clicking outside or pressing Escape, kept for this visit. */
const drafts = new Map<string, unknown>();

/**
 * Keeps what was typed in a modal's form when the modal is closed without saving, and puts it back
 * when the same modal opens again. Call `saved()` once the save succeeds, and `discard()` when the
 * person presses Cancel; both forget the draft. Keyed by record, e.g. `client:<id>` or `client:new`.
 */
export function useFormDraft<T extends FieldValues>(key: string, form: UseFormReturn<T>) {
  const done = useRef(false);

  useEffect(() => {
    const initial = JSON.stringify(form.getValues());
    const stored = drafts.get(key) as T | undefined;
    if (stored) form.reset(stored, { keepDefaultValues: true });
    return () => {
      const values = form.getValues();
      if (done.current || JSON.stringify(values) === initial) drafts.delete(key);
      else drafts.set(key, values);
    };
  }, [key, form]);

  return {
    saved: () => {
      done.current = true;
      drafts.delete(key);
    },
    discard: () => {
      done.current = true;
      drafts.delete(key);
    },
  };
}
