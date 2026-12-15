"use client";

import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { DatePicker } from "@/components/shared/date-picker";
import { Field } from "@/components/shared/form-layout";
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
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { crmKeys } from "@/features/crm/api";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";

export function NewEnquiry({ onSaved }: { onSaved: () => void }) {
  const [open, setOpen] = useState(false);
  const [date, setDate] = useState("");
  const qc = useQueryClient();
  const save = useMutation({
    mutationFn: (body: S["ManualEnquiryIn"]) => call(api.POST("/api/v1/leads", { body })),
  });

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const value = (key: string) => String(form.get(key) ?? "").trim();
    if (!value("phone") && !value("email")) {
      toast.error("Add a mobile number or email so you can follow up.");
      return;
    }
    try {
      await save.mutateAsync({
        name: value("name"),
        phone: value("phone") || null,
        email: value("email") || null,
        event_date: value("date") || null,
        message: value("message") || null,
        channel: value("channel") as S["ManualEnquiryIn"]["channel"],
      });
      await qc.invalidateQueries({ queryKey: crmKeys.leads });
      setOpen(false);
      onSaved();
      toast.success("Enquiry added.");
    } catch (error) {
      showError(error, "Couldn't save this enquiry.");
    }
  }

  return (
    <>
      <Button
        onClick={() => {
          setDate("");
          setOpen(true);
        }}
      >
        New enquiry
      </Button>
      <Dialog
        open={open}
        onOpenChange={(value) => {
          if (!save.isPending) setOpen(value);
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>New enquiry</DialogTitle>
            <DialogDescription>Add an enquiry you received outside Slate.</DialogDescription>
          </DialogHeader>
          <form className="space-y-4" onSubmit={submit}>
            <Field label="Name" htmlFor="lead-new-name">
              <Input id="lead-new-name" name="name" autoComplete="name" required maxLength={120} />
            </Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Mobile" htmlFor="lead-new-phone">
                <Input id="lead-new-phone" name="phone" type="tel" autoComplete="tel" maxLength={30} />
              </Field>
              <Field label="Email" htmlFor="lead-new-email">
                <Input id="lead-new-email" name="email" type="email" autoComplete="email" maxLength={254} />
              </Field>
              <Field label="Source" htmlFor="lead-new-source">
                <NativeSelect id="lead-new-source" name="channel">
                  <option value="phone">Phone call</option>
                  <option value="whatsapp">WhatsApp</option>
                  <option value="instagram">Instagram</option>
                  <option value="referral">Referral</option>
                  <option value="walk_in">Walk-in</option>
                  <option value="other">Other</option>
                </NativeSelect>
              </Field>
              <Field label="Event date" htmlFor="lead-new-date">
                <DatePicker id="lead-new-date" name="date" value={date} onChange={setDate} />
              </Field>
            </div>
            <Field label="What are they looking for?" htmlFor="lead-new-message">
              <Textarea id="lead-new-message" name="message" maxLength={2000} rows={3} />
            </Field>
            <DialogFooter>
              <Button type="submit" state={save.status} disabled={save.isPending}>
                {save.isPending ? "Saving…" : "Save enquiry"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}
