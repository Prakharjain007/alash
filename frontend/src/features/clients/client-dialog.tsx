"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Controller, useFieldArray, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { ChoiceSelect } from "@/components/shared/choice-select";
import { Field } from "@/components/shared/form-layout";
import { PhoneInput } from "@/components/shared/phone-input";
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
import { useSaveClient, type S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { CLIENT_SOURCES, CONTACT_RELATIONS } from "@/lib/choices";
import { AiFillButton } from "@/components/shared/ai-fill";
import { useFormDraft } from "@/lib/form-draft";
import { mobile, optionalMobile, toLocalMobile } from "@/lib/phone";
import { useRegion } from "@/lib/region";

const MAX_CONTACTS = 4;

const schema = z.object({
  full_name: z.string().trim().min(1, "Enter the client's name").max(120),
  phone: mobile,
  email: z.union([z.literal(""), z.email("Enter a valid email address")]),
  city: z.string().trim().max(80),
  source: z.string().trim().max(40),
  company: z.string().trim().max(120),
  gstin: z.string().trim().max(20),
  notes: z.string().max(5000),
  contacts: z
    .array(
      z.object({
        name: z.string().trim().min(1, "Enter a name").max(120),
        phone: optionalMobile,
        relation: z.string().trim().max(60),
      }),
    )
    .max(MAX_CONTACTS),
});
type Values = z.infer<typeof schema>;

const blank = (v: string) => (v.trim() === "" ? null : v.trim());

function ClientDialogBody({
  onOpenChange,
  client,
  onSaved,
  announceSave = true,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  client?: S["ClientOut"];
  onSaved?: (client: S["ClientOut"]) => void;
  announceSave?: boolean;
}) {
  const save = useSaveClient();
  const { gst } = useRegion();
  const [error, setError] = useState<string | null>(null);
  const hasBusiness = Boolean(client?.company || client?.gstin);
  const [showBusiness, setShowBusiness] = useState(hasBusiness);
  const form = useForm<Values>({
    defaultValues: {
      full_name: client?.full_name ?? "",
      phone: toLocalMobile(client?.phone),
      email: client?.email ?? "",
      city: client?.city ?? "",
      source: client?.source ?? "",
      company: client?.company ?? "",
      gstin: client?.gstin ?? "",
      notes: client?.notes ?? "",
      contacts: (client?.contacts ?? []).map((c) => ({
        name: c.name,
        phone: toLocalMobile(c.phone),
        relation: c.relation ?? "",
      })),
    },
    resolver: zodResolver(schema),
    mode: "onTouched",
  });
  const contacts = useFieldArray({ control: form.control, name: "contacts" });
  const draft = useFormDraft(`client:${client?.id ?? "new"}`, form);

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      const saved = await save.mutateAsync({
        id: client?.id,
        body: {
          full_name: values.full_name,
          phone: blank(values.phone),
          email: blank(values.email),
          city: blank(values.city),
          source: blank(values.source),
          company: blank(values.company),
          gstin: blank(values.gstin),
          notes: blank(values.notes),
          contacts: values.contacts.map((c) => ({
            name: c.name,
            phone: blank(c.phone),
            relation: blank(c.relation),
          })),
        },
      });
      if (announceSave) toast.success(client ? "Client updated" : "Client added");
      onSaved?.(saved);
      draft.saved();
      onOpenChange(false);
    } catch (e) {
      if (e instanceof ApiError) {
        const fields = e.fieldErrors();
        for (const [field, message] of Object.entries(fields)) {
          form.setError(field as keyof Values, { message });
        }
        if (fields.gstin) setShowBusiness(true);
        if (Object.keys(fields).length === 0) setError(e.message);
      } else setError("Couldn't save the client.");
    }
  });

  const errors = form.formState.errors;
  return (
    <>
      <DialogHeader>
        <div className="flex flex-wrap items-center justify-between gap-2 pr-8">
          <DialogTitle>{client ? "Edit client" : "Add client"}</DialogTitle>
          {client ? null : (
            <AiFillButton
              kind="client"
              onDraft={(d) => {
                const c = d.client;
                if (!c) return;
                if (c.full_name) form.setValue("full_name", c.full_name);
                if (c.phone) form.setValue("phone", toLocalMobile(c.phone));
                if (c.email) form.setValue("email", c.email);
                if (c.city) form.setValue("city", c.city);
                const note = [c.message, c.event_date ? `Event date: ${c.event_date}` : null]
                  .filter(Boolean)
                  .join(". ");
                if (note) form.setValue("notes", note);
              }}
            />
          )}
        </div>
        <DialogDescription>
          {client
            ? "Changes show on all of this client's bookings."
            : "Name and mobile are needed. Quotations, reminders and galleries go to this mobile on WhatsApp."}
        </DialogDescription>
      </DialogHeader>
      <form
        onSubmit={onSubmit}
        className="-mx-1 max-h-[65vh] space-y-4 overflow-y-auto px-1"
        noValidate
        id="client-form"
      >
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <Field label="Name" required htmlFor="client-name" error={errors.full_name?.message}>
          <Input
            id="client-name"
            placeholder="e.g. Priya Sharma"
            aria-invalid={errors.full_name ? true : undefined}
            aria-describedby={errors.full_name ? "client-name-error" : undefined}
            {...form.register("full_name")}
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Mobile" required htmlFor="client-phone" error={errors.phone?.message}>
            <PhoneInput
              id="client-phone"
              aria-invalid={errors.phone ? true : undefined}
              aria-describedby={errors.phone ? "client-phone-error" : undefined}
              {...form.register("phone")}
            />
          </Field>
          <Field label="City" htmlFor="client-city">
            <Input id="client-city" {...form.register("city")} />
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Email" htmlFor="client-email" error={errors.email?.message}>
            <Input
              id="client-email"
              type="email"
              aria-invalid={errors.email ? true : undefined}
              aria-describedby={errors.email ? "client-email-error" : undefined}
              {...form.register("email")}
            />
          </Field>
          <Field label="Where they found you" htmlFor="client-source">
            <Controller
              control={form.control}
              name="source"
              render={({ field }) => (
                <ChoiceSelect
                  id="client-source"
                  options={CLIENT_SOURCES}
                  value={field.value}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                  placeholder="Choose"
                />
              )}
            />
          </Field>
        </div>

        <fieldset className="space-y-3">
          <legend className="text-ink text-subsection font-semibold">Family contacts</legend>
          <p className="text-ink-soft text-caption">
            Others you speak to, like the bride&apos;s father or the groom&apos;s sister. Up to {MAX_CONTACTS}
            .
          </p>
          {contacts.fields.map((field, index) => (
            <div
              key={field.id}
              className="border-line grid items-start gap-3 rounded-lg border p-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]"
            >
              <Field
                label="Name"
                required
                htmlFor={`cc-${index}-name`}
                error={errors.contacts?.[index]?.name?.message}
              >
                <Input id={`cc-${index}-name`} {...form.register(`contacts.${index}.name`)} />
              </Field>
              <Field label="Relation" htmlFor={`cc-${index}-relation`}>
                <Controller
                  control={form.control}
                  name={`contacts.${index}.relation`}
                  render={({ field }) => (
                    <ChoiceSelect
                      id={`cc-${index}-relation`}
                      options={CONTACT_RELATIONS}
                      value={field.value}
                      onChange={field.onChange}
                      onBlur={field.onBlur}
                      placeholder="Choose"
                    />
                  )}
                />
              </Field>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="sm:mt-6.5"
                aria-label={`Remove family contact ${index + 1}`}
                onClick={() => contacts.remove(index)}
              >
                <Trash2 className="size-4" aria-hidden />
              </Button>
              <Field
                label="Mobile"
                htmlFor={`cc-${index}-phone`}
                error={errors.contacts?.[index]?.phone?.message}
                className="sm:col-span-2"
              >
                <PhoneInput id={`cc-${index}-phone`} {...form.register(`contacts.${index}.phone`)} />
              </Field>
            </div>
          ))}
          {contacts.fields.length < MAX_CONTACTS ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => contacts.append({ name: "", phone: "", relation: "" })}
            >
              <Plus className="size-4" aria-hidden /> Add family contact
            </Button>
          ) : null}
        </fieldset>

        {showBusiness ? (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Company" htmlFor="client-company">
              <Input id="client-company" {...form.register("company")} />
            </Field>
            <Field
              label={gst ? "GSTIN" : "Tax ID"}
              htmlFor="client-gstin"
              error={errors.gstin?.message}
              hint={gst ? "Printed on invoices to a business." : undefined}
            >
              <Input id="client-gstin" className="uppercase" {...form.register("gstin")} />
            </Field>
          </div>
        ) : (
          <Button type="button" variant="ghost" size="sm" onClick={() => setShowBusiness(true)}>
            <Plus className="size-4" aria-hidden /> Add company and {gst ? "GSTIN" : "tax ID"}
          </Button>
        )}

        <Field label="Notes" htmlFor="client-notes">
          <Textarea id="client-notes" rows={3} {...form.register("notes")} />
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
          form="client-form"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Saving…" : client ? "Save changes" : "Add client"}
        </Button>
      </DialogFooter>
    </>
  );
}

export function ClientDialog(props: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  client?: S["ClientOut"];
  onSaved?: (client: S["ClientOut"]) => void;
  announceSave?: boolean;
}) {
  // The form mounts only while open, so each opening starts from fresh values.
  return (
    <Dialog open={props.open} onOpenChange={props.onOpenChange}>
      <DialogContent className="sm:max-w-xl">
        {props.open ? <ClientDialogBody {...props} /> : null}
      </DialogContent>
    </Dialog>
  );
}
