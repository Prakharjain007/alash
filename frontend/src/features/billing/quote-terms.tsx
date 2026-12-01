"use client";

import { ArrowDown, ArrowUp, X } from "lucide-react";
import Link from "next/link";

import { Field } from "@/components/shared/form-layout";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/native-select";
import type { S } from "@/features/studio-data";

import { moveItem } from "./api";

/** The terms a quotation prints: none picked (null) means the letterhead's terms. */
export function pickedTerms(
  ids: string[] | null,
  library: S["TermsSnippetOut"][],
): { id: string; title: string; body: string }[] {
  if (!ids) return [];
  const byId = new Map(library.map((t) => [t.id, t]));
  return ids.flatMap((id) => {
    const t = byId.get(id);
    return t ? [{ id, title: t.title, body: t.body }] : [];
  });
}

/**
 * The maker's Terms section: pick terms from the studio's library and order them, or leave the
 * letterhead's terms. The chosen wording is copied into the version when it is sent.
 */
export function QuoteTerms({
  ids,
  library,
  letterheadTerms,
  onChange,
}: {
  ids: string[] | null;
  library: S["TermsSnippetOut"][] | undefined;
  letterheadTerms: string | null | undefined;
  onChange: (ids: string[] | null) => void;
}) {
  const all = library ?? [];
  const chosen = pickedTerms(ids, all);
  const available = all.filter((t) => !chosen.some((c) => c.id === t.id));
  const current = chosen.map((c) => c.id);

  return (
    <div className="space-y-3">
      {ids === null ? (
        <div className="space-y-1">
          <p className="text-ink-soft text-sm">Printing your letterhead&apos;s terms and conditions.</p>
          {letterheadTerms?.trim() ? (
            <p className="text-ink-muted text-caption line-clamp-3 whitespace-pre-line">{letterheadTerms}</p>
          ) : (
            <p className="text-ink-muted text-caption">This letterhead has no terms yet.</p>
          )}
        </div>
      ) : chosen.length === 0 ? (
        <p className="text-ink-soft text-sm">No terms picked: the PDF prints no terms and conditions.</p>
      ) : (
        <ol className="space-y-2">
          {chosen.map((t, i) => (
            <li key={t.id} className="border-line flex items-start gap-2 rounded-lg border px-3 py-2">
              <div className="min-w-0 flex-1">
                <p className="text-ink text-sm font-medium">{t.title}</p>
                <p className="text-ink-muted text-caption line-clamp-2 whitespace-pre-line">{t.body}</p>
              </div>
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                aria-label={`Move ${t.title} up`}
                disabled={i === 0}
                onClick={() => onChange(moveItem(current, i, -1))}
              >
                <ArrowUp />
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                aria-label={`Move ${t.title} down`}
                disabled={i === chosen.length - 1}
                onClick={() => onChange(moveItem(current, i, 1))}
              >
                <ArrowDown />
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                aria-label={`Remove ${t.title}`}
                onClick={() => onChange(current.filter((id) => id !== t.id))}
              >
                <X />
              </Button>
            </li>
          ))}
        </ol>
      )}
      {available.length > 0 ? (
        <Field label="Add terms from your library" htmlFor="qm-terms-add">
          <NativeSelect
            id="qm-terms-add"
            value=""
            onChange={(e) => e.target.value && onChange([...current, e.target.value])}
          >
            <option value="">Choose terms</option>
            {available.map((t) => (
              <option key={t.id} value={t.id}>
                {t.title}
              </option>
            ))}
          </NativeSelect>
        </Field>
      ) : null}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        {ids !== null ? (
          <Button type="button" variant="ghost" size="sm" onClick={() => onChange(null)}>
            Use the letterhead&apos;s terms instead
          </Button>
        ) : null}
        <Link
          href="/settings/billing#terms-library"
          className="text-ink hover:text-burgundy text-sm font-medium underline"
        >
          {all.length ? "Edit the terms library" : "Add terms to your library"}
        </Link>
      </div>
    </div>
  );
}
