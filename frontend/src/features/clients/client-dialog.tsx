"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Field } from "@/components/shared/form-layout";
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
import { useFormDraft } from "@/lib/form-draft";
import { PhoneInput } from "@/components/shared/phone-input";
import { mobile, toLocalMobile } from "@/lib/phone";

const schema = z.object({
  full_name: z.string().trim().min(1, "Enter the client's name").max(120),
  phone: mobile,
  email: z.union([z.literal(""), z.email("Enter a valid email address")]),
  city: z.string().trim().max(80),
  notes: z.string().max(5000),
});
type Values = z.infer<typeof schema>;

const blank = (v: string) => (v.trim() === "" ? null : v.trim());

function ClientDialogBody({
  onOpenChange,
  client,
  onSaved,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  client?: S["ClientOut"];
  onSaved?: (client: S["ClientOut"]) => void;
}) {
  const save = useSaveClient();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<Values>({
    defaultValues: {
      full_name: client?.full_name ?? "",
      phone: toLocalMobile(client?.phone),
      email: client?.email ?? "",
      city: client?.city ?? "",
      notes: client?.notes ?? "",
    },
    resolver: zodResolver(schema),
  });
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
          notes: blank(values.notes),
        },
      });
      toast.success(client ? "Client updated" : "Client added");
      onSaved?.(saved);
      draft.saved();
      onOpenChange(false);
    } catch (e) {
      if (e instanceof ApiError) {
        const fields = e.fieldErrors();
        for (const [field, message] of Object.entries(fields)) {
          form.setError(field as keyof Values, { message });
        }
        if (Object.keys(fields).length === 0) setError(e.message);
      } else setError("Couldn't save the client.");
    }
  });

  const errors = form.formState.errors;
  return (
    <>
      <DialogHeader>
        <DialogTitle>{client ? "Edit client" : "Add client"}</DialogTitle>
        <DialogDescription>
          {client
            ? "Changes show on all of this client's bookings."
            : "Only the name is required. Add a mobile to share quotations on WhatsApp."}
        </DialogDescription>
      </DialogHeader>
      <form onSubmit={onSubmit} className="space-y-4" noValidate id="client-form">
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
        <Field label="Email" htmlFor="client-email" error={errors.email?.message}>
          <Input
            id="client-email"
            type="email"
            aria-invalid={errors.email ? true : undefined}
            aria-describedby={errors.email ? "client-email-error" : undefined}
            {...form.register("email")}
          />
        </Field>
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
        <Button type="submit" form="client-form" disabled={form.formState.isSubmitting}>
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
}) {
  // The form mounts only while open, so each opening starts from fresh values.
  return (
    <Dialog open={props.open} onOpenChange={props.onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        {props.open ? <ClientDialogBody {...props} /> : null}
      </DialogContent>
    </Dialog>
  );
}
