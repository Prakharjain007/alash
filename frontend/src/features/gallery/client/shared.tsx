"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { FieldError } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { ApiError } from "@/lib/api/errors";
import { cn } from "@/lib/utils";
import { PhoneInput } from "@/components/shared/phone-input";
import { optionalMobile } from "@/lib/phone";

/** Gallery themes: CSS variables applied to the client-facing pages. */
export const THEME_STYLE: Record<string, React.CSSProperties> = {
  classic: {
    "--g-bg": "#ffffff",
    "--g-ink": "#1b2340",
    "--g-soft": "#545c75",
    "--g-accent": "#1b2340",
  } as React.CSSProperties,
  marigold: {
    "--g-bg": "#fff8e8",
    "--g-ink": "#3b2a05",
    "--g-soft": "#7a6331",
    "--g-accent": "#e3a008",
  } as React.CSSProperties,
  night: {
    "--g-bg": "#11152a",
    "--g-ink": "#f2f3f7",
    "--g-soft": "#a8afc5",
    "--g-accent": "#e3a008",
  } as React.CSSProperties,
  pastel: {
    "--g-bg": "#f7f2f8",
    "--g-ink": "#3a2a45",
    "--g-soft": "#7b6888",
    "--g-accent": "#b05f8f",
  } as React.CSSProperties,
  editorial: {
    "--g-bg": "#f3f3f1",
    "--g-ink": "#111111",
    "--g-soft": "#555555",
    "--g-accent": "#111111",
  } as React.CSSProperties,
  film: {
    "--g-bg": "#1b2340",
    "--g-ink": "#f5f6f8",
    "--g-soft": "#b7bdd0",
    "--g-accent": "#e3a008",
  } as React.CSSProperties,
};

/** Public pages: 44px minimum touch target for buttons and links. */
export const TAP = "h-11 px-4 text-sm";

/**
 * The studio's brand at the top of every public page: a thin band in the studio's brand colour,
 * then the logo (or the name when there is no logo). `actions` sit on the right.
 */
export function BrandBar({
  name,
  logoUrl,
  brandColor,
  actions,
  className,
}: {
  name: string;
  logoUrl: string | null | undefined;
  brandColor: string | null | undefined;
  actions?: React.ReactNode;
  className?: string;
}) {
  return (
    <>
      <div aria-hidden className="h-1 w-full" style={{ background: brandColor ?? "currentColor" }} />
      <div className={cn("flex min-h-16 items-center justify-between gap-3 py-3", className)}>
        {logoUrl ? (
          // eslint-disable-next-line @next/next/no-img-element -- signed logo URL
          <img src={logoUrl} alt={name} className="h-10 max-w-[55%] object-contain object-left" />
        ) : (
          <span className="text-subsection truncate font-semibold">{name}</span>
        )}
        {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
      </div>
    </>
  );
}

const schema = z
  .object({
    name: z.string().trim().min(1, "Enter your name").max(120),
    phone: optionalMobile,
    email: z.union([z.literal(""), z.email("Enter a valid email")]),
    message: z.string().max(2000),
  })
  .refine((v) => v.phone || v.email, { message: "Add a mobile number or email", path: ["phone"] });

/** The Enquire button: sends a lead to the studio's CRM. */
export function EnquireButton({
  post,
  studioName,
  primary = false,
  className,
}: {
  post: (body: object) => Promise<unknown>;
  studioName: string;
  /** True where enquiring is the page's main action (the portfolio page). */
  primary?: boolean;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", phone: "", email: "", message: "" },
  });
  const onSubmit = form.handleSubmit(async (v) => {
    try {
      await post({
        name: v.name,
        phone: v.phone || null,
        email: v.email || null,
        message: v.message || null,
      });
      toast.success(`Sent. ${studioName} will get back to you.`);
      setOpen(false);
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
    <>
      <Button
        variant={primary ? "default" : "outline"}
        className={cn(TAP, className)}
        onClick={() => setOpen(true)}
      >
        Enquire
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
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
              <Label htmlFor="enq-msg">Message</Label>
              <Textarea
                id="enq-msg"
                rows={3}
                placeholder="Date, city and the kind of event"
                {...form.register("message")}
              />
            </div>
            <Button type="submit" className={cn(TAP, "w-full")} disabled={form.formState.isSubmitting}>
              {form.formState.isSubmitting ? "Sending…" : "Send enquiry"}
            </Button>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}

/** After a download, invite the visitor to follow the studio (PRD L). */
export function useInstagramPrompt(url: string | null | undefined) {
  return () => {
    if (!url) return;
    toast("Enjoying the photos?", {
      action: { label: "Follow on Instagram", onClick: () => window.open(url, "_blank", "noopener") },
      duration: 8000,
    });
  };
}
