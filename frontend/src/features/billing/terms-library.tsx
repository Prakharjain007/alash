"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowDown, ArrowUp, ScrollText } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Panel, Section } from "@/components/layout/page";
import { Field } from "@/components/shared/form-layout";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { showError } from "@/lib/notify";

import { moveItem, useDeleteTerms, useReorderTerms, useSaveTerms, useTermsLibrary } from "./api";

const termsSchema = z.object({
  title: z.string().trim().min(1, "Give these terms a name").max(120, "Keep the name under 120 characters"),
  body: z.string().trim().min(1, "Write the terms").max(3000, "Keep the terms under 3,000 characters"),
});
type TermsValues = z.infer<typeof termsSchema>;

function TermsForm({ snippet, onDone }: { snippet?: S["TermsSnippetOut"]; onDone: () => void }) {
  const save = useSaveTerms();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<TermsValues>({
    resolver: zodResolver(termsSchema),
    defaultValues: { title: snippet?.title ?? "", body: snippet?.body ?? "" },
  });
  const onSubmit = form.handleSubmit(async (v) => {
    setError(null);
    try {
      await save.mutateAsync({ ...v, id: snippet?.id });
      toast.success(snippet ? "Terms saved" : "Terms added");
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save the terms.");
    }
  });
  const errors = form.formState.errors;
  return (
    <>
      <DialogHeader>
        <DialogTitle>{snippet ? `Edit ${snippet.title}` : "Add terms"}</DialogTitle>
        <DialogDescription>
          A named set of terms you can pick on any quotation. Sent quotations keep the wording they were sent
          with.
        </DialogDescription>
      </DialogHeader>
      <form id="terms-form" noValidate className="space-y-4" onSubmit={onSubmit}>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <Field
          label="Name"
          required
          htmlFor="terms-title"
          hint="Only you see this, e.g. Destination weddings."
          error={errors.title?.message}
        >
          <Input id="terms-title" {...form.register("title")} />
        </Field>
        <Field
          label="Terms"
          required
          htmlFor="terms-body"
          hint="One point per line. Printed under Terms and conditions on the quotation PDF."
          error={errors.body?.message}
        >
          <Textarea id="terms-body" rows={8} {...form.register("body")} />
        </Field>
      </form>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          Cancel
        </Button>
        <Button
          type="submit"
          form="terms-form"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Saving…" : "Save terms"}
        </Button>
      </DialogFooter>
    </>
  );
}

/** Settings, Billing: the studio's terms library (add, edit, reorder, delete). */
export function TermsLibrary() {
  const terms = useTermsLibrary();
  const reorder = useReorderTerms();
  const remove = useDeleteTerms();
  const [dialog, setDialog] = useState<{ open: boolean; snippet?: S["TermsSnippetOut"] }>({ open: false });
  const rows = terms.data ?? [];

  function move(index: number, step: -1 | 1) {
    reorder.mutate(
      moveItem(
        rows.map((r) => r.id),
        index,
        step,
      ),
      { onError: (e) => showError(e, "Couldn't change the order.") },
    );
  }

  function confirmDelete(snippet: S["TermsSnippetOut"]) {
    if (!window.confirm(`Delete "${snippet.title}"? Quotations already sent keep their wording.`)) return;
    remove.mutate(snippet.id, {
      onSuccess: () => toast.success("Terms deleted"),
      onError: (e) => showError(e, "Couldn't delete the terms."),
    });
  }

  return (
    <Section
      icon={ScrollText}
      id="terms-library"
      title="Terms library"
      description="Named terms and conditions to pick from on each quotation. A quotation with none picked prints its letterhead's terms."
      actions={
        <Button variant="outline" onClick={() => setDialog({ open: true })}>
          Add terms
        </Button>
      }
    >
      {terms.isPending ? <RowsSkeleton rows={2} /> : null}
      {terms.isError ? <ErrorState error={terms.error} onRetry={() => terms.refetch()} /> : null}
      {!terms.data ? null : rows.length === 0 ? (
        <EmptyState
          title="No saved terms yet"
          body="Add terms you use for some clients only, such as destination weddings or album-only orders."
        />
      ) : (
        <Panel flush>
          <ul className="divide-line divide-y">
            {rows.map((t, i) => (
              <li key={t.id} className="flex items-start gap-3 px-5 py-4">
                <div className="min-w-0 flex-1 space-y-0.5">
                  <p className="text-ink text-sm font-medium">{t.title}</p>
                  <p className="text-ink-soft line-clamp-2 text-sm whitespace-pre-line">{t.body}</p>
                </div>
                <div className="flex shrink-0 items-center gap-1">
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    aria-label={`Move ${t.title} up`}
                    disabled={i === 0 || reorder.isPending}
                    onClick={() => move(i, -1)}
                  >
                    <ArrowUp />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    aria-label={`Move ${t.title} down`}
                    disabled={i === rows.length - 1 || reorder.isPending}
                    onClick={() => move(i, 1)}
                  >
                    <ArrowDown />
                  </Button>
                  <RowActions
                    label={`Actions for ${t.title}`}
                    actions={[
                      { label: "Edit", onSelect: () => setDialog({ open: true, snippet: t }) },
                      { label: "Delete", destructive: true, onSelect: () => confirmDelete(t) },
                    ]}
                  />
                </div>
              </li>
            ))}
          </ul>
        </Panel>
      )}
      <Dialog open={dialog.open} onOpenChange={(open) => setDialog((s) => ({ ...s, open }))}>
        <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-lg">
          {dialog.open ? (
            <TermsForm snippet={dialog.snippet} onDone={() => setDialog({ open: false })} />
          ) : null}
        </DialogContent>
      </Dialog>
    </Section>
  );
}
