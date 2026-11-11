"use client";

import { LockKeyhole, Stamp } from "lucide-react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { Field, FormActions } from "@/components/shared/form-layout";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { billingKeys, useLockStatus, useProfiles, useStates } from "@/features/billing/api";
import { BillingGate } from "@/features/billing/billing-gate";
import { ProfileDialog } from "@/features/billing/dialogs";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

const passcodeSchema = z.object({
  current: z.string(),
  passcode: z.union([z.literal(""), z.string().regex(/^\d{4,8}$/, "Use 4 to 8 digits")]),
});

function PasscodeForm({ isSet }: { isSet: boolean }) {
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof passcodeSchema>>({
    resolver: zodResolver(passcodeSchema),
    defaultValues: { current: "", passcode: "" },
  });
  const onSubmit = form.handleSubmit(async (v) => {
    setError(null);
    try {
      await call(
        api.PUT("/api/v1/billing/lock/passcode", {
          body: { passcode: v.passcode || null, current_passcode: v.current || null },
        }),
      );
      await qc.invalidateQueries({ queryKey: billingKeys.lock });
      toast.success(v.passcode ? "Billing passcode saved" : "Billing passcode removed");
      form.reset({ current: "", passcode: "" });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save the passcode.");
    }
  });
  const errors = form.formState.errors;
  const newError = errors.passcode?.message ?? error ?? undefined;
  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      <p className="text-ink-soft text-sm">
        {isSet
          ? "Billing is protected. Anyone opening invoices, payments or expenses enters this passcode; it relocks after 15 idle minutes."
          : "Add a 4 to 8 digit passcode so billing pages need it even when someone else uses a signed-in computer."}
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        {isSet ? (
          <Field label="Current passcode" required htmlFor="pc-current">
            <Input id="pc-current" type="password" inputMode="numeric" {...form.register("current")} />
          </Field>
        ) : null}
        <Field
          label={isSet ? "New passcode (leave empty to remove)" : "Passcode"}
          htmlFor="pc-new"
          hint="4 to 8 digits."
          error={newError}
        >
          <Input
            id="pc-new"
            type="password"
            inputMode="numeric"
            aria-invalid={Boolean(newError)}
            aria-describedby={newError ? "pc-new-error" : "pc-new-hint"}
            {...form.register("passcode")}
          />
        </Field>
      </div>
      <FormActions>
        <Button type="submit" disabled={form.formState.isSubmitting}>
          {isSet ? "Update passcode" : "Set passcode"}
        </Button>
      </FormActions>
    </form>
  );
}

function Letterheads() {
  const profiles = useProfiles();
  const states = useStates();
  const [dialog, setDialog] = useState<{ open: boolean; profile?: S["ProfileOut"] }>({ open: false });
  const stateName = (code: string | null) =>
    states.data?.find((s) => s.code === code)?.name ?? "State not set";
  return (
    <Section
      icon={Stamp}
      id="letterheads"
      title="Letterheads"
      description="The business name, GSTIN, state and numbering printed on invoices and receipts."
      actions={
        <Button variant="outline" onClick={() => setDialog({ open: true })}>
          Add letterhead
        </Button>
      }
    >
      {profiles.isPending ? <RowsSkeleton rows={2} /> : null}
      {profiles.isError ? <ErrorState error={profiles.error} onRetry={() => profiles.refetch()} /> : null}
      {!profiles.data ? null : profiles.data.length === 0 ? (
        <EmptyState title="No letterheads yet" body="Add one before you raise your first invoice." />
      ) : (
        <Panel flush>
          <ul className="divide-line divide-y">
            {profiles.data.map((p) => (
              <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <div className="min-w-0 space-y-0.5">
                  <p className="text-ink flex flex-wrap items-center gap-2 text-sm font-medium">
                    {p.name}
                    {p.is_default ? <Badge variant="neutral">Default</Badge> : null}
                  </p>
                  <p className="text-ink-soft text-sm">
                    {p.gstin ? `GSTIN ${p.gstin}` : "No GSTIN"}, {stateName(p.state_code)}
                  </p>
                  <p className="text-ink-muted text-caption">
                    Next invoice {p.invoice_prefix}
                    {String(p.next_invoice_number).padStart(4, "0")}, next receipt {p.receipt_prefix}
                    {String(p.next_receipt_number).padStart(4, "0")}
                  </p>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  aria-label={`Edit ${p.name}`}
                  onClick={() => setDialog({ open: true, profile: p })}
                >
                  Edit
                </Button>
              </li>
            ))}
          </ul>
        </Panel>
      )}
      <ProfileDialog
        open={dialog.open}
        profile={dialog.profile}
        onOpenChange={(open) => setDialog((s) => ({ ...s, open }))}
      />
    </Section>
  );
}

export default function BillingSettingsPage() {
  const lock = useLockStatus();
  return (
    <>
      <PageHeader
        title="Billing and invoices"
        description="Letterheads for quotations, invoices and receipts, and the passcode that guards billing pages."
      />
      <BillingGate>
        <div className="space-y-8">
          <Letterheads />
          <Section icon={LockKeyhole} id="passcode" title="Billing passcode">
            <Panel>
              {lock.data ? <PasscodeForm isSet={lock.data.passcode_set} /> : <RowsSkeleton rows={2} />}
            </Panel>
          </Section>
        </div>
      </BillingGate>
    </>
  );
}
