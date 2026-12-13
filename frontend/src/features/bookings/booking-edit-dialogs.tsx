"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Controller, useFieldArray, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { FieldError } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useRefreshBookings, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { useFormDraft } from "@/lib/form-draft";
import { ApiError, call } from "@/lib/api/errors";
import { paiseToRupeesInput, rupeesToPaise } from "@/lib/format";
import { PhoneInput } from "@/components/shared/phone-input";
import { mobile, optionalMobile, toLocalMobile } from "@/lib/phone";
import { ChoiceSelect } from "@/components/shared/choice-select";
import { NativeSelect } from "@/components/ui/native-select";
import { CONTACT_RELATIONS } from "@/lib/choices";
import { usePackages } from "@/features/packages/api";
import { useRegion } from "@/lib/region";

const detailsSchema = z.object({
  title: z.string().trim().min(2, "Give the booking a name").max(160),
  package_name: z.string().max(120),
  package_id: z.string(),
  couple_phone: optionalMobile,
  couple_phone_2: optionalMobile,
  total: z.string().refine((v) => rupeesToPaise(v) !== null, "Enter an amount in rupees"),
  notes: z.string().max(5000),
});

function BookingDetailsDialogBody({
  onOpenChange,
  booking,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  booking: S["OrderOut"];
}) {
  const { symbol } = useRegion();
  const refresh = useRefreshBookings();
  const [error, setError] = useState<string | null>(null);
  const showMoney = booking.total_amount_paise !== null;
  const packages = usePackages();
  const packageNames = ["Custom", ...(packages.data ?? []).map((p) => p.name)];
  const form = useForm<z.infer<typeof detailsSchema>>({
    defaultValues: {
      title: booking.title,
      package_name: booking.package_name ?? "",
      package_id: booking.package_id ?? "",
      couple_phone: toLocalMobile(booking.couple_phone),
      couple_phone_2: toLocalMobile(booking.couple_phone_2),
      total: paiseToRupeesInput(booking.total_amount_paise ?? 0),
      notes: booking.notes ?? "",
    },
    resolver: zodResolver(detailsSchema),
  });
  const draft = useFormDraft(`booking-details:${booking.id}`, form);

  const onSubmit = form.handleSubmit(async (v) => {
    setError(null);
    try {
      const updated = await call(
        api.PATCH("/api/v1/bookings/{order_id}", {
          params: { path: { order_id: booking.id } },
          body: {
            title: v.title,
            package_name: v.package_name.trim() || null,
            package_id: v.package_id || null,
            couple_phone: v.couple_phone.trim() || null,
            couple_phone_2: v.couple_phone_2.trim() || null,
            notes: v.notes.trim() || null,
            ...(showMoney ? { total_amount_paise: rupeesToPaise(v.total) ?? 0 } : {}),
          },
        }),
      );
      refresh(updated);
      toast.success("Booking updated");
      draft.saved();
      onOpenChange(false);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save the changes.");
    }
  });

  const errors = form.formState.errors;
  return (
    <>
      <DialogHeader>
        <DialogTitle>Edit booking</DialogTitle>
      </DialogHeader>
      <form id="details-form" noValidate className="space-y-4" onSubmit={onSubmit}>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <div>
          <Label required htmlFor="bd-title">
            Booking name
          </Label>
          <Input id="bd-title" {...form.register("title")} />
          <FieldError message={errors.title?.message} />
        </div>
        <div>
          <Label htmlFor="bd-package">Package</Label>
          <Controller
            control={form.control}
            name="package_name"
            render={({ field, fieldState }) => (
              <NativeSelect
                id="bd-package"
                value={field.value}
                aria-invalid={!!fieldState.error || undefined}
                onBlur={field.onBlur}
                onChange={(e) => {
                  field.onChange(e.target.value);
                  form.setValue(
                    "package_id",
                    packages.data?.find((x) => x.name === e.target.value)?.id ?? "",
                  );
                }}
              >
                <option value="">No package</option>
                {field.value && !packageNames.includes(field.value) ? (
                  <option value={field.value}>{field.value}</option>
                ) : null}
                {packageNames.map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </NativeSelect>
            )}
          />
        </div>
        <div>
          <Label htmlFor="bd-couple">Couple&apos;s mobile (WhatsApp)</Label>
          <PhoneInput id="bd-couple" {...form.register("couple_phone")} />
          {errors.couple_phone?.message ? (
            <FieldError message={errors.couple_phone.message} />
          ) : (
            <p className="text-ink-muted text-caption mt-1">
              Their album selection link goes here. Leave empty to use the client&apos;s mobile.
            </p>
          )}
        </div>
        <div>
          <Label htmlFor="bd-couple-2">Second mobile (optional)</Label>
          <PhoneInput id="bd-couple-2" {...form.register("couple_phone_2")} />
          {errors.couple_phone_2?.message ? (
            <FieldError message={errors.couple_phone_2.message} />
          ) : (
            <p className="text-ink-muted text-caption mt-1">
              The partner&apos;s number, so both get the link.
            </p>
          )}
        </div>
        {showMoney ? (
          <div>
            <Label required htmlFor="bd-total">
              Total ({symbol})
            </Label>
            <Input id="bd-total" inputMode="decimal" {...form.register("total")} />
            <FieldError message={errors.total?.message} />
            <p className="text-ink-soft mt-1 text-xs">Record money received as payments below the booking.</p>
          </div>
        ) : null}
        <div>
          <Label htmlFor="bd-notes">Notes</Label>
          <Textarea id="bd-notes" rows={3} {...form.register("notes")} />
        </div>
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
          form="details-form"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Saving…" : "Save changes"}
        </Button>
      </DialogFooter>
    </>
  );
}

export function BookingDetailsDialog(props: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  booking: S["OrderOut"];
}) {
  // The form mounts only while open, so each opening starts from fresh values.
  return (
    <Dialog open={props.open} onOpenChange={props.onOpenChange}>
      <DialogContent>{props.open ? <BookingDetailsDialogBody {...props} /> : null}</DialogContent>
    </Dialog>
  );
}

const contactsSchema = z.object({
  contacts: z
    .array(
      z.object({
        name: z.string().trim().min(1, "Enter a name").max(120),
        phone: mobile,
        relation: z.string().max(60),
      }),
    )
    .max(2),
});

function ContactsDialogBody({
  onOpenChange,
  booking,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  booking: S["OrderOut"];
}) {
  const refresh = useRefreshBookings();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof contactsSchema>>({
    defaultValues: {
      contacts: booking.contacts.map((c) => ({
        name: c.name,
        phone: toLocalMobile(c.phone),
        relation: c.relation ?? "",
      })),
    },
    resolver: zodResolver(contactsSchema),
  });
  const draft = useFormDraft(`booking-contacts:${booking.id}`, form);
  const list = useFieldArray({ control: form.control, name: "contacts" });

  const onSubmit = form.handleSubmit(async ({ contacts }) => {
    setError(null);
    try {
      const updated = await call(
        api.PUT("/api/v1/bookings/{order_id}/contacts", {
          params: { path: { order_id: booking.id } },
          body: { contacts: contacts.map((c) => ({ ...c, relation: c.relation.trim() || null })) },
        }),
      );
      refresh(updated);
      toast.success("Contacts updated");
      draft.saved();
      onOpenChange(false);
    } catch (e) {
      if (e instanceof ApiError) {
        const fields = e.fieldErrors();
        setError(Object.values(fields)[0] ?? e.message);
      } else setError("Couldn't save the contacts.");
    }
  });

  return (
    <>
      <DialogHeader>
        <DialogTitle>Contacts on the day</DialogTitle>
      </DialogHeader>
      <form id="contacts-form" noValidate className="space-y-4" onSubmit={onSubmit}>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        {list.fields.map((field, index) => (
          <div
            key={field.id}
            className="grid items-start gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)_auto]"
          >
            <div>
              <Label required htmlFor={`cd-${index}-name`}>
                Name
              </Label>
              <Input id={`cd-${index}-name`} {...form.register(`contacts.${index}.name`)} />
              <FieldError message={form.formState.errors.contacts?.[index]?.name?.message} />
            </div>
            <div>
              <Label required htmlFor={`cd-${index}-phone`}>
                Mobile
              </Label>
              <PhoneInput id={`cd-${index}-phone`} {...form.register(`contacts.${index}.phone`)} />
              <FieldError message={form.formState.errors.contacts?.[index]?.phone?.message} />
            </div>
            <div>
              <Label htmlFor={`cd-${index}-relation`}>Relation</Label>
              <Controller
                control={form.control}
                name={`contacts.${index}.relation`}
                render={({ field, fieldState }) => (
                  <ChoiceSelect
                    id={`cd-${index}-relation`}
                    options={CONTACT_RELATIONS}
                    value={field.value}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    invalid={!!fieldState.error}
                    placeholder="Choose"
                  />
                )}
              />
            </div>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="mt-5"
              aria-label={`Remove contact ${index + 1}`}
              onClick={() => list.remove(index)}
            >
              <Trash2 className="size-4" />
            </Button>
          </div>
        ))}
        {list.fields.length < 2 ? (
          <Button
            type="button"
            variant="outline"
            onClick={() => list.append({ name: "", phone: "", relation: "" })}
          >
            <Plus className="size-4" aria-hidden /> Add contact
          </Button>
        ) : null}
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
          form="contacts-form"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Saving…" : "Save contacts"}
        </Button>
      </DialogFooter>
    </>
  );
}

export function ContactsDialog(props: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  booking: S["OrderOut"];
}) {
  // The form mounts only while open, so each opening starts from fresh values.
  return (
    <Dialog open={props.open} onOpenChange={props.onOpenChange}>
      <DialogContent className="sm:max-w-xl">
        {props.open ? <ContactsDialogBody {...props} /> : null}
      </DialogContent>
    </Dialog>
  );
}
