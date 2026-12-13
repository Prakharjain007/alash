"use client";

import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { Field } from "@/components/shared/form-layout";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan } from "@/features/auth/me-context";
import { displayPhone } from "@/features/clients/people";
import { useCrew, useDeleteCrew, useSaveCrew, type S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { useFormDraft } from "@/lib/form-draft";
import { formatPaise, paiseToRupeesInput, rupeesToPaise } from "@/lib/format";
import { cn } from "@/lib/utils";
import { PhoneActions } from "@/components/shared/phone-actions";
import { PhoneInput } from "@/components/shared/phone-input";
import { optionalMobile, toLocalMobile } from "@/lib/phone";
import { ChoiceSelect } from "@/components/shared/choice-select";
import { CREW_ROLES } from "@/lib/choices";
import { useRegion } from "@/lib/region";

const schema = z.object({
  name: z.string().trim().min(1, "Enter a name").max(120),
  role: z.string().trim().min(1, "Enter a role").max(60),
  phone: optionalMobile,
  rate: z
    .string()
    .refine((v) => v.trim() === "" || rupeesToPaise(v) !== null, "Enter a daily rate in rupees"),
  notes: z.string().max(2000),
});
type Values = z.infer<typeof schema>;

type CrewDialogProps = { open: boolean; onOpenChange: (o: boolean) => void; member?: S["CrewOut"] };

function CrewDialog(props: CrewDialogProps) {
  // The form mounts only while open, so each opening starts from fresh values.
  return (
    <Dialog open={props.open} onOpenChange={props.onOpenChange}>
      <DialogContent className="sm:max-w-lg">{props.open ? <CrewForm {...props} /> : null}</DialogContent>
    </Dialog>
  );
}

/** aria props that tie an input to the error line `Field` renders below it. */
function invalid(id: string, message?: string) {
  return message ? { "aria-invalid": true, "aria-describedby": `${id}-error` } : {};
}

function CrewForm({ onOpenChange, member }: CrewDialogProps) {
  const { symbol } = useRegion();
  const save = useSaveCrew();
  const can = useCan();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: member?.name ?? "",
      role: member?.role ?? "",
      phone: toLocalMobile(member?.phone),
      rate: paiseToRupeesInput(member?.daily_rate_paise),
      notes: member?.notes ?? "",
    },
  });
  const draft = useFormDraft(`crew:${member?.id ?? "new"}`, form);

  const onSubmit = form.handleSubmit(async (v) => {
    setError(null);
    try {
      await save.mutateAsync({
        id: member?.id,
        body: {
          name: v.name,
          role: v.role,
          phone: v.phone.trim() || null,
          notes: v.notes.trim() || null,
          ...(can("finance.read") ? { daily_rate_paise: rupeesToPaise(v.rate) } : {}),
        },
      });
      toast.success(member ? "Crew member updated" : "Crew member added");
      draft.saved();
      onOpenChange(false);
    } catch (e) {
      if (e instanceof ApiError && e.fieldErrors().phone)
        form.setError("phone", { message: e.fieldErrors().phone });
      else setError(e instanceof ApiError ? e.message : "Couldn't save.");
    }
  });

  const errors = form.formState.errors;
  return (
    <>
      <DialogHeader>
        <DialogTitle>{member ? `Edit ${member.name}` : "Add crew member"}</DialogTitle>
        <DialogDescription>
          Crew don&apos;t sign in. You assign them to functions and send them details on WhatsApp.
        </DialogDescription>
      </DialogHeader>
      <form id="crew-form" noValidate className="space-y-4" onSubmit={onSubmit}>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <Field label="Name" required htmlFor="crew-name" error={errors.name?.message}>
          <Input id="crew-name" {...invalid("crew-name", errors.name?.message)} {...form.register("name")} />
        </Field>
        <Field label="Role" required htmlFor="crew-role" error={errors.role?.message}>
          <Controller
            control={form.control}
            name="role"
            render={({ field, fieldState }) => (
              <ChoiceSelect
                id="crew-role"
                options={CREW_ROLES}
                value={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
                invalid={!!fieldState.error}
                placeholder="Choose a role"
              />
            )}
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Mobile (for WhatsApp)" htmlFor="crew-phone" error={errors.phone?.message}>
            <PhoneInput
              id="crew-phone"
              {...invalid("crew-phone", errors.phone?.message)}
              {...form.register("phone")}
            />
          </Field>
          {can("finance.read") ? (
            <Field label={`Daily rate (${symbol})`} htmlFor="crew-rate" error={errors.rate?.message}>
              <Input
                id="crew-rate"
                inputMode="decimal"
                className="tabular-nums"
                {...invalid("crew-rate", errors.rate?.message)}
                {...form.register("rate")}
              />
            </Field>
          ) : null}
        </div>
        <Field label="Notes" htmlFor="crew-notes">
          <Input id="crew-notes" {...form.register("notes")} />
        </Field>
      </form>
      <DialogFooter>
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            draft.discard();
            onOpenChange(false);
          }}
        >
          Cancel
        </Button>
        <Button
          type="submit"
          form="crew-form"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Saving…" : member ? "Save changes" : "Add crew member"}
        </Button>
      </DialogFooter>
    </>
  );
}

export default function CrewPage() {
  const can = useCan();
  const [showInactive, setShowInactive] = useState(false);
  const [dialog, setDialog] = useState<{ open: boolean; member?: S["CrewOut"] }>({ open: false });
  const query = useCrew(showInactive);
  const save = useSaveCrew();
  const remove = useDeleteCrew();
  const writable = can("crew.write");
  const showRate = can("finance.read");

  async function toggleActive(member: S["CrewOut"]) {
    try {
      await save.mutateAsync({ id: member.id, body: { is_active: !member.is_active } });
      toast.success(member.is_active ? `${member.name} marked inactive` : `${member.name} is active again`);
    } catch (e) {
      showError(e, "Couldn't update.");
    }
  }

  async function del(member: S["CrewOut"]) {
    try {
      await remove.mutateAsync(member.id);
      toast.success(`${member.name} removed`);
    } catch (e) {
      showError(e, "Couldn't remove.");
    }
  }

  return (
    <PageContainer>
      <PageHeader
        title="Crew"
        description="Freelancers you hire per function. They don't need an account; send them details on WhatsApp."
        actions={
          <>
            <Link href="/crew/schedule" className={buttonVariants({ variant: "outline" })}>
              Schedule
            </Link>
            {can("billing.manage") ? (
              <Link href="/billing/reports?tab=crew" className={buttonVariants({ variant: "outline" })}>
                Payouts
              </Link>
            ) : null}
            {writable ? <Button onClick={() => setDialog({ open: true })}>Add crew member</Button> : null}
          </>
        }
      />
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-ink-soft flex min-h-9 items-center gap-2 text-sm">
            <Checkbox checked={showInactive} onCheckedChange={(v) => setShowInactive(Boolean(v))} />
            Show inactive crew
          </label>
        </div>
        {query.isPending ? <RowsSkeleton /> : null}
        {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}
        {query.data?.length === 0 ? (
          <EmptyState
            tone="info"
            title="No crew yet"
            body="Add second shooters, videographers and drone operators so you can assign them to functions."
            action={
              writable ? (
                <Button onClick={() => setDialog({ open: true })}>Add crew member</Button>
              ) : undefined
            }
          />
        ) : null}
        {query.data && query.data.length > 0 ? (
          <Panel flush>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead className="hidden md:table-cell">Role</TableHead>
                  <TableHead className="hidden md:table-cell">Mobile</TableHead>
                  <TableHead className="w-0">Contact</TableHead>
                  {showRate ? (
                    <TableHead className="hidden text-right sm:table-cell">Daily rate</TableHead>
                  ) : null}
                  {writable ? (
                    <TableHead className="w-0">
                      <span className="sr-only">Actions</span>
                    </TableHead>
                  ) : null}
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.map((m) => (
                  <TableRow key={m.id}>
                    <TableCell className={cn("font-medium", m.is_active ? "text-ink" : "text-ink-soft")}>
                      <span className="inline-flex items-center gap-2">
                        {m.name}
                        {m.is_active ? null : <Badge variant="neutral">Inactive</Badge>}
                      </span>
                      {/* Phones drop the Role and Mobile columns: the role sits under the name. */}
                      <span className="text-ink-muted text-caption block font-normal md:hidden">
                        {m.role}
                        {showRate && m.daily_rate_paise != null ? (
                          <span className="sm:hidden"> · {formatPaise(m.daily_rate_paise)}/day</span>
                        ) : null}
                      </span>
                    </TableCell>
                    <TableCell className="text-ink-soft hidden md:table-cell">{m.role}</TableCell>
                    <TableCell className="hidden tabular-nums md:table-cell">
                      {m.phone ? displayPhone(m.phone) : <span className="text-ink-muted">—</span>}
                    </TableCell>
                    <TableCell>
                      {m.phone ? (
                        <PhoneActions phone={m.phone} name={m.name} className="-ml-2" />
                      ) : (
                        <span className="text-ink-muted">—</span>
                      )}
                    </TableCell>
                    {showRate ? (
                      <TableCell className="hidden text-right tabular-nums sm:table-cell">
                        {m.daily_rate_paise == null ? (
                          <span className="text-ink-muted">—</span>
                        ) : (
                          formatPaise(m.daily_rate_paise)
                        )}
                      </TableCell>
                    ) : null}
                    {writable ? (
                      <TableCell className="text-right">
                        <RowActions
                          label={`Actions for ${m.name}`}
                          actions={[
                            { label: "Edit", onSelect: () => setDialog({ open: true, member: m }) },
                            {
                              label: m.is_active ? "Mark inactive" : "Reactivate",
                              onSelect: () => toggleActive(m),
                            },
                            { label: "Remove", destructive: true, onSelect: () => del(m) },
                          ]}
                        />
                      </TableCell>
                    ) : null}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Panel>
        ) : null}
      </div>
      <CrewDialog
        open={dialog.open}
        member={dialog.member}
        onOpenChange={(open) => setDialog((s) => ({ ...s, open }))}
      />
    </PageContainer>
  );
}
