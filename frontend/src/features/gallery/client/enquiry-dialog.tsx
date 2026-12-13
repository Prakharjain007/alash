"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { DatePicker } from "@/components/shared/date-picker";
import { PhoneInput } from "@/components/shared/phone-input";
import { FieldError } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { ApiError } from "@/lib/api/errors";
import { optionalMobile } from "@/lib/phone";
import { cn } from "@/lib/utils";

import { TAP } from "./shared";

const schema = z
  .object({
    name: z.string().trim().min(1, "Enter your name").max(120),
    phone: optionalMobile,
    email: z.union([z.literal(""), z.email("Enter a valid email")]),
    event_date: z.string(),
    message: z.string().max(2000),
  })
  .refine((v) => v.phone || v.email, { message: "Add a mobile number or email", path: ["phone"] });

/**
 * The enquiry form behind the Enquire button. Its own chunk (form + validation + calendar), loaded
 * only when someone opens it, so public gallery pages stay light.
 */
export function EnquiryDialog({
  open,
  onOpenChange,
  post,
  studioName,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  post: (body: object) => Promise<unknown>;
  studioName: string;
}) {
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", phone: "", email: "", event_date: "", message: "" },
  });
  const onSubmit = form.handleSubmit(async (v) => {
    try {
      await post({
        name: v.name,
        phone: v.phone || null,
        email: v.email || null,
        event_date: v.event_date || null,
        message: v.message || null,
      });
      toast.success(`Sent. ${studioName} will get back to you.`);
      onOpenChange(false);
      form.reset();
    } catch (e) {
      toast.error(
        e instanceof ApiError
          ? (Object.values(e.fieldErrors())[0] ?? e.message)
          : "Couldn't send. Try again.",
      );
    }
  });
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Ask {studioName} about your event</DialogTitle>
          <DialogDescription>They&apos;ll reply on the number or email you give.</DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} noValidate className="space-y-4">
          <div>
            <Label htmlFor="enq-name">Your name</Label>
            <Input id="enq-name" className="h-11" {...form.register("name")} />
            <FieldError message={form.formState.errors.name?.message} />
          </div>
          <div>
            <Label htmlFor="enq-phone">Mobile</Label>
            <PhoneInput id="enq-phone" {...form.register("phone")} />
            <FieldError message={form.formState.errors.phone?.message} />
          </div>
          <div>
            <Label htmlFor="enq-email">Email</Label>
            <Input id="enq-email" className="h-11" type="email" {...form.register("email")} />
            <FieldError message={form.formState.errors.email?.message} />
          </div>
          <div>
            <Label htmlFor="enq-date">Event date (if you know it)</Label>
            <Controller
              control={form.control}
              name="event_date"
              render={({ field }) => (
                <DatePicker
                  id="enq-date"
                  size="lg"
                  value={field.value}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                  fromDate={new Date()}
                />
              )}
            />
          </div>
          <div>
            <Label htmlFor="enq-msg">Message</Label>
            <Textarea
              id="enq-msg"
              rows={3}
              placeholder="e.g. Indore, a wedding with 3 functions"
              {...form.register("message")}
            />
          </div>
          <Button
            type="submit"
            className={cn(TAP, "w-full")}
            state={form.formState.isSubmitting ? "pending" : "idle"}
            disabled={form.formState.isSubmitting}
          >
            {form.formState.isSubmitting ? "Sending…" : "Send enquiry"}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
