"use client";

import { ListOrdered, LockKeyhole, Palette, ReceiptText, Stamp } from "lucide-react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { InvoiceDesigner } from "@/features/billing/invoice-design";
import { Field, FormActions } from "@/components/shared/form-layout";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import {
  billingKeys,
  useBillingSettings,
  useLockStatus,
  useProfiles,
  useSaveBillingSettings,
  useStates,
} from "@/features/billing/api";
import { useCan } from "@/features/auth/me-context";
import { BillingGate } from "@/features/billing/billing-gate";
import { ProfileDialog } from "@/features/billing/dialogs";
import { PlanPresets, ReminderRuleSettings } from "@/features/billing/plan-settings";
import { TermsLibrary } from "@/features/billing/terms-library";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { useRegion } from "@/lib/region";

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
        <Button
          type="submit"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {isSet ? "Update passcode" : "Set passcode"}
        </Button>
      </FormActions>
    </form>
  );
}

function AutomaticInvoices() {
  const settings = useBillingSettings();
  const save = useSaveBillingSettings();
  const on = settings.data?.auto_invoice_on_booking ?? false;
  return (
    <Section
      tone="gold"
      icon={ReceiptText}
      id="automatic-invoices"
      title="Automatic invoices"
      description="Bill bookings without making each invoice by hand."
    >
      <Panel>
        {settings.isPending ? <RowsSkeleton rows={1} /> : null}
        {settings.isError ? <ErrorState error={settings.error} onRetry={() => settings.refetch()} /> : null}
        {settings.data ? (
          <label className="flex items-start gap-3">
            <Checkbox
              className="mt-0.5"
              checked={on}
              disabled={save.isPending}
              onCheckedChange={(v) =>
                save.mutate(
                  { auto_invoice_on_booking: Boolean(v), quote_price_display: null },
                  {
                    onSuccess: (d) =>
                      toast.success(
                        d.auto_invoice_on_booking
                          ? "Automatic invoices turned on"
                          : "Automatic invoices turned off",
                      ),
                    onError: (e) => showError(e, "Couldn't save the setting."),
                  },
                )
              }
            />
            <span className="space-y-1">
              <span className="text-ink block text-sm font-medium">
                Create the invoice when a booking is marked booked
              </span>
              <span className="text-ink-soft block text-sm">
                It uses the default letterhead and the agreed quotation&apos;s items, or one line for the
                booking total. Payments for the booking count towards it as you record them, and if the
                booking total changes the invoice is revised, until you edit the invoice yourself.
              </span>
            </span>
          </label>
        ) : null}
      </Panel>
    </Section>
  );
}

const PRICE_DISPLAY_HINT: Record<S["BillingSettings"]["quote_price_display"], string> = {
  itemised:
    "The PDF, the web quote and the WhatsApp message list every price (functions, discount, add-ons, tax), and invoices made from the quote get one line each.",
  total_only:
    "The family sees one total. Chosen add-ons fold into it, optional ones say prices on request, and invoices made from the quote get a single line.",
};

function QuotationPrices() {
  const settings = useBillingSettings();
  const save = useSaveBillingSettings();
  const can = useCan();
  const value = settings.data?.quote_price_display ?? "itemised";
  return (
    <Section
      tone="gold"
      icon={ListOrdered}
      id="quotation-prices"
      title="Quotation prices"
      description="How quotations show money. Each quotation can choose differently in its Design tab, and a sent version keeps its choice."
    >
      <Panel>
        {settings.isPending ? <RowsSkeleton rows={1} /> : null}
        {settings.isError ? <ErrorState error={settings.error} onRetry={() => settings.refetch()} /> : null}
        {settings.data ? (
          <Field label="Show prices" htmlFor="quote-price-display" hint={PRICE_DISPLAY_HINT[value]}>
            <NativeSelect
              id="quote-price-display"
              className="sm:max-w-xs"
              value={value}
              disabled={save.isPending || !can("billing.manage")}
              onChange={(e) =>
                save.mutate(
                  {
                    auto_invoice_on_booking: settings.data.auto_invoice_on_booking,
                    quote_price_display: e.target.value as S["BillingSettings"]["quote_price_display"],
                  },
                  {
                    onSuccess: (d) =>
                      toast.success(
                        d.quote_price_display === "total_only"
                          ? "Quotations now show only the total"
                          : "Quotations now list every price",
                      ),
                    onError: (err) => showError(err, "Couldn't save the setting."),
                  },
                )
              }
            >
              <option value="itemised">Itemised, every price line by line</option>
              <option value="total_only">Total only</option>
            </NativeSelect>
          </Field>
        ) : null}
      </Panel>
    </Section>
  );
}

function Letterheads() {
  const { gst } = useRegion();
  const profiles = useProfiles();
  const states = useStates();
  const [dialog, setDialog] = useState<{ open: boolean; profile?: S["ProfileOut"] }>({ open: false });
  const stateName = (code: string | null) =>
    states.data?.find((s) => s.code === code)?.name ?? "State not set";
  return (
    <Section
      tone="gold"
      icon={Stamp}
      id="letterheads"
      title="Letterheads"
      description={
        gst
          ? "The business name, GSTIN, state and numbering printed on invoices and receipts."
          : "The business name, address, tax and numbering printed on invoices and receipts."
      }
      actions={
        <Button variant="outline" onClick={() => setDialog({ open: true })}>
          Add letterhead
        </Button>
      }
    >
      {profiles.isPending ? <RowsSkeleton rows={2} /> : null}
      {profiles.isError ? <ErrorState error={profiles.error} onRetry={() => profiles.refetch()} /> : null}
      {!profiles.data ? null : profiles.data.length === 0 ? (
        <EmptyState
          tone="gold"
          title="No letterheads yet"
          body="Add one before you raise your first invoice."
        />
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
                    {gst
                      ? `${p.gstin ? `GSTIN ${p.gstin}` : "No GSTIN"}, ${stateName(p.state_code)}`
                      : (p.address ?? "Address not set")}
                  </p>
                  <p className="text-ink-muted text-caption">
                    Next invoice {p.invoice_prefix}
                    {String(p.next_invoice_number).padStart(4, "0")}, next receipt {p.receipt_prefix}
                    {String(p.next_receipt_number).padStart(4, "0")}, next quotation {p.quote_prefix}
                    {String(p.next_quote_number).padStart(4, "0")}, quotes valid {p.quote_valid_days} days
                    {p.signature_url ? ", signature added" : ""}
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
        description="Letterheads for quotations, invoices and receipts, your terms library, and the passcode that guards billing pages."
      />
      <BillingGate inline>
        <div className="space-y-8">
          <Letterheads />
          <TermsLibrary />
          <QuotationPrices />
          <AutomaticInvoices />
          <PlanPresets />
          <ReminderRuleSettings />
          <Section
            tone="gold"
            icon={Palette}
            id="invoice-design"
            title="Invoice design"
            description="Template, colour, column names and what prints after the total, for invoices, receipts and booking sheets. The preview shows your latest invoice."
          >
            <Panel>
              <InvoiceDesigner />
            </Panel>
          </Section>
          <Section tone="gold" icon={LockKeyhole} id="passcode" title="Billing passcode">
            <Panel>
              {lock.data ? <PasscodeForm isSet={lock.data.passcode_set} /> : <RowsSkeleton rows={2} />}
            </Panel>
          </Section>
        </div>
      </BillingGate>
    </>
  );
}
