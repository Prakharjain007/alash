"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { DatePicker } from "@/components/shared/date-picker";
import { Field } from "@/components/shared/form-layout";
import { PhoneInput } from "@/components/shared/phone-input";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useRefreshBookings, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { optionalMobile } from "@/lib/phone";

const schema = z.object({
  name: z.string().trim().min(1, "Enter the client's name").max(120),
  phone: optionalMobile,
  event: z.string().trim().min(1, "Name the event").max(120),
  date: z.string().min(1, "Pick the date"),
});
type Values = z.infer<typeof schema>;

/**
 * The fast way to deliver photos: a client, a booking with one event and no amount, then straight
 * to uploading. Money, more functions and crew can be added to the booking later.
 */
export function QuickGallery({ variant = "outline" }: { variant?: "outline" | "default" }) {
  const [open, setOpen] = useState(false);
  const router = useRouter();
  const refresh = useRefreshBookings();
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", phone: "", event: "Wedding", date: "" },
  });
  const { errors } = form.formState;

  const onSubmit = form.handleSubmit(async (v) => {
    try {
      const client = await call(
        api.POST("/api/v1/clients", { body: { full_name: v.name, phone: v.phone || null } }),
      );
      const booking = await call(
        api.POST("/api/v1/bookings", {
          body: {
            client_id: client.id,
            title: `${v.name}: ${v.event}`,
            total_amount_paise: 0,
            advance_paise: 0,
            advance_method: "cash",
            status: "confirmed",
            // a clash only warns; the quick path doesn't stop for it
            acknowledge_clashes: true,
            functions: [{ name: v.event, event_date: v.date, date_tentative: false }],
          } satisfies S["OrderCreate"],
        }),
      );
      refresh(booking);
      toast.success("Gallery ready. Upload the photos, then share it from the Album selection tab.");
      setOpen(false);
      form.reset();
      router.push(`/bookings/${booking.id}?tab=photos`);
    } catch (e) {
      toast.error(
        e instanceof ApiError
          ? (Object.values(e.fieldErrors())[0] ?? e.message)
          : "Couldn't create the gallery. Try again.",
      );
    }
  });

  return (
    <>
      <Button variant={variant} onClick={() => setOpen(true)}>
        Quick gallery
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Deliver photos now</DialogTitle>
            <DialogDescription>
              Just the basics. You can add the amount, more functions and crew to the booking later.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={onSubmit} noValidate className="space-y-4">
            <Field label="Client or couple" htmlFor="qg-name" error={errors.name?.message}>
              <Input id="qg-name" placeholder="e.g. Riya and Aman" {...form.register("name")} />
            </Field>
            <Field label="Their mobile (optional)" htmlFor="qg-phone" error={errors.phone?.message}>
              <PhoneInput id="qg-phone" {...form.register("phone")} />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Event" htmlFor="qg-event" error={errors.event?.message}>
                <Input id="qg-event" {...form.register("event")} />
              </Field>
              <Field label="Date" htmlFor="qg-date" error={errors.date?.message}>
                <Controller
                  control={form.control}
                  name="date"
                  render={({ field }) => (
                    <DatePicker
                      id="qg-date"
                      value={field.value}
                      onChange={field.onChange}
                      onBlur={field.onBlur}
                    />
                  )}
                />
              </Field>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="ghost" onClick={() => setOpen(false)}>
                Cancel
              </Button>
              <Button
                type="submit"
                state={form.formState.isSubmitting ? "pending" : "idle"}
                disabled={form.formState.isSubmitting}
              >
                {form.formState.isSubmitting ? "Creating…" : "Create and upload"}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}
