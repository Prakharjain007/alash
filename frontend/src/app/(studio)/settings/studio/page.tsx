"use client";

import { AtSign, Bell, Building2, Globe, Image, Plus, QrCode, Stamp, X } from "lucide-react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Controller, useFieldArray, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { Field, FormActions } from "@/components/shared/form-layout";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { SocialIcon } from "@/components/shared/social-icon";
import { StudioQrCard } from "@/features/gallery/studio-qr-card";
import { BookingReminders } from "@/features/studio/booking-reminders";
import { LogoUpload } from "@/features/studio/logo-upload";
import { RegionSettings } from "@/features/studio/region-settings";
import { WhiteLabelSetting } from "@/features/studio/white-label";
import { keys, useStudio, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { optionalMobile, toLocalMobile } from "@/lib/phone";
import { PhoneInput } from "@/components/shared/phone-input";

const url = z.union([z.literal(""), z.url("Enter a full link starting with https://")]);
const schema = z.object({
  name: z.string().trim().min(2, "Use at least 2 characters").max(120),
  brand_color: z.string().regex(/^#[0-9a-fA-F]{6}$/, "Pick a colour"),
  phone: optionalMobile,
  email: z.union([z.literal(""), z.email("Enter a valid email address")]),
  address: z.string().max(300),
  city: z.string().max(80),
  website: url,
  instagram: url,
  google_review_url: url,
  facebook: url,
  youtube: url,
  whatsapp: optionalMobile,
  lead_whatsapp_alerts: z.boolean(),
  team_tools: z.boolean(),
  other_links: z
    .array(
      z.object({
        label: z.string().trim().min(1, "Name the link, e.g. Pinterest").max(40),
        url: z.url("Enter a full link starting with https://"),
      }),
    )
    .max(5),
});
type Values = z.infer<typeof schema>;
type FieldDef = {
  name: Exclude<keyof Values, "other_links" | "lead_whatsapp_alerts" | "team_tools">;
  icon?: "whatsapp" | "instagram" | "facebook" | "youtube" | "website";
  label: string;
  type?: string;
  wide?: boolean;
  placeholder?: string;
};
const CONTACT: FieldDef[] = [
  { name: "phone", label: "Studio mobile", type: "tel" },
  { name: "email", label: "Studio email", type: "email" },
  { name: "address", label: "Address", wide: true },
  { name: "city", label: "City" },
];
const LINKS: FieldDef[] = [
  { name: "whatsapp", label: "WhatsApp number", type: "tel", icon: "whatsapp" },
  {
    name: "instagram",
    label: "Instagram",
    type: "url",
    placeholder: "e.g. https://instagram.com/yourstudio",
    icon: "instagram",
  },
  {
    name: "facebook",
    label: "Facebook",
    type: "url",
    placeholder: "e.g. https://facebook.com/yourstudio",
    icon: "facebook",
  },
  {
    name: "youtube",
    label: "YouTube",
    type: "url",
    placeholder: "e.g. https://youtube.com/@yourstudio",
    icon: "youtube",
  },
  {
    name: "google_review_url",
    label: "Google review link",
    type: "url",
    placeholder: "e.g. https://g.page/r/yourstudio/review",
  },
  {
    name: "website",
    label: "Website",
    type: "url",
    placeholder: "e.g. https://yourstudio.in",
    icon: "website",
  },
];

export default function StudioSettingsPage() {
  const qc = useQueryClient();
  const studio = useStudio();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { other_links: [], lead_whatsapp_alerts: false, team_tools: true },
  });
  const others = useFieldArray({ control: form.control, name: "other_links" });
  const whatsapp = useWatch({ control: form.control, name: "whatsapp" }) ?? "";

  useEffect(() => {
    const s = studio.data;
    if (!s) return;
    form.reset({
      name: s.name,
      brand_color: s.brand_color ?? "#1b2340",
      phone: toLocalMobile(s.phone),
      email: s.email ?? "",
      address: s.address ?? "",
      city: s.city ?? "",
      website: s.website ?? "",
      instagram: s.instagram ?? "",
      google_review_url: s.google_review_url ?? "",
      facebook: s.facebook ?? "",
      youtube: s.youtube ?? "",
      whatsapp: toLocalMobile(s.whatsapp),
      lead_whatsapp_alerts: s.lead_whatsapp_alerts,
      team_tools: !s.solo_mode,
      other_links: s.other_links ?? [],
    });
  }, [studio.data, form]);

  const onSubmit = form.handleSubmit(async (v) => {
    setError(null);
    const blank = (x: string) => x.trim() || null;
    try {
      const saved = await call(
        api.PATCH("/api/v1/studios/current", {
          body: {
            name: v.name,
            brand_color: v.brand_color,
            phone: blank(v.phone),
            email: blank(v.email),
            address: blank(v.address),
            city: blank(v.city),
            website: blank(v.website),
            instagram: blank(v.instagram),
            google_review_url: blank(v.google_review_url),
            facebook: blank(v.facebook),
            youtube: blank(v.youtube),
            whatsapp: blank(v.whatsapp),
            lead_whatsapp_alerts: v.lead_whatsapp_alerts,
            solo_mode: !v.team_tools,
            other_links: v.other_links,
          },
        }),
      );
      qc.setQueryData(keys.studio, saved);
      toast.success("Studio details saved");
    } catch (e) {
      if (e instanceof ApiError) {
        const fields = e.fieldErrors();
        for (const [field, message] of Object.entries(fields))
          form.setError(field as keyof Values, { message });
        if (Object.keys(fields).length === 0) setError(e.message);
      } else setError("Couldn't save the changes.");
    }
  });

  if (studio.isPending) return <RowsSkeleton rows={6} />;
  if (studio.isError) return <ErrorState error={studio.error} onRetry={() => studio.refetch()} />;
  const errors = form.formState.errors;

  const input = (f: FieldDef) => (
    <Field
      key={f.name}
      label={
        f.icon ? (
          <span className="inline-flex items-center gap-1.5">
            <SocialIcon kind={f.icon} className="text-ink-soft size-4" />
            {f.label}
          </span>
        ) : (
          f.label
        )
      }
      htmlFor={f.name}
      error={errors[f.name]?.message}
      className={f.wide ? "sm:col-span-2" : undefined}
    >
      {f.type === "tel" ? (
        <PhoneInput
          id={f.name}
          aria-invalid={Boolean(errors[f.name])}
          aria-describedby={errors[f.name] ? `${f.name}-error` : undefined}
          {...form.register(f.name)}
        />
      ) : (
        <Input
          id={f.name}
          type={f.type ?? "text"}
          placeholder={f.placeholder}
          aria-invalid={Boolean(errors[f.name])}
          aria-describedby={errors[f.name] ? `${f.name}-error` : undefined}
          {...form.register(f.name)}
        />
      )}
    </Field>
  );

  return (
    <>
      <PageHeader
        title="Studio details"
        description="Your studio's name, logo, contacts and region, filled in once. They appear on your quotes, invoices, galleries, studio website and Spotlight pages."
      />

      <Section icon={Image} id="logo" title="Logo" description="Saved as soon as it uploads.">
        <Panel>
          <LogoUpload
            studio={studio.data}
            onUploaded={(s: S["StudioOut"]) => qc.setQueryData(keys.studio, s)}
          />
        </Panel>
      </Section>

      <Section
        icon={Globe}
        id="region"
        title="Region"
        description="Where your studio works: it sets the currency, phone code, tax and time zone."
      >
        <RegionSettings key={`${studio.data.country}:${studio.data.timezone}`} studio={studio.data} />
      </Section>

      <Section
        icon={Bell}
        id="booking-reminders"
        title="Booking reminders"
        description="Choose what your studio tracks. Reminders appear in the notification bell and stop once the detail is filled in."
      >
        <BookingReminders key={studio.data.id} studio={studio.data} />
      </Section>

      <Section
        icon={Stamp}
        id="white-label"
        title="White label"
        description="Show clients only your brand, never ours."
      >
        <WhiteLabelSetting studio={studio.data} />
      </Section>

      <Section
        icon={QrCode}
        id="studio-qr"
        title="Studio QR"
        description="One printed code that lists the events you choose, so guests can find their photos."
      >
        <StudioQrCard />
      </Section>

      <form onSubmit={onSubmit} noValidate className="space-y-8">
        <Section
          icon={Building2}
          id="details"
          title="Studio details"
          description="The name and accent colour on everything clients see."
        >
          <Panel className="space-y-4">
            {error ? (
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            ) : null}
            <div className="grid gap-4 sm:grid-cols-[1fr_auto]">
              <Field label="Studio name" required htmlFor="name" error={errors.name?.message}>
                <Input
                  id="name"
                  aria-invalid={Boolean(errors.name)}
                  aria-describedby={errors.name ? "name-error" : undefined}
                  {...form.register("name")}
                />
              </Field>
              <Field label="Brand colour" htmlFor="brand_color">
                <Input id="brand_color" type="color" className="w-20 p-1" {...form.register("brand_color")} />
              </Field>
            </div>
            <label className="border-line flex items-start gap-3 border-t pt-4">
              <Controller
                control={form.control}
                name="team_tools"
                render={({ field }) => (
                  <Checkbox
                    className="mt-0.5"
                    checked={field.value}
                    onCheckedChange={(v) => field.onChange(Boolean(v))}
                  />
                )}
              />
              <span className="space-y-1">
                <span className="text-ink block text-sm font-medium">Show team and crew tools</span>
                <span className="text-ink-soft block text-sm">
                  Turn on when you work with second shooters, editors or freelance crew. Working alone? Leave
                  it off to keep the menu short. It turns on by itself when someone joins your studio.
                </span>
              </span>
            </label>
          </Panel>
        </Section>

        <Section
          icon={AtSign}
          id="contact"
          title="Contact and social links"
          description="How clients and guests reach you. Your social links are clickable on quotations, invoices, galleries and guest photo pages."
        >
          <Panel className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">{CONTACT.map(input)}</div>
            <div className="border-line grid gap-4 border-t pt-4 sm:grid-cols-2">{LINKS.map(input)}</div>
            <label className="border-line flex items-start gap-3 border-t pt-4">
              <Controller
                control={form.control}
                name="lead_whatsapp_alerts"
                render={({ field }) => (
                  <Checkbox
                    className="mt-0.5"
                    checked={field.value}
                    onCheckedChange={(v) => field.onChange(Boolean(v))}
                  />
                )}
              />
              <span className="space-y-1">
                <span className="text-ink block text-sm font-medium">
                  Send new enquiries to this WhatsApp number
                </span>
                <span className="text-ink-soft block text-sm">
                  {whatsapp.trim()
                    ? "When someone taps Enquire on a gallery or Spotlight page, you get their name, number and message on WhatsApp. They also stay in Leads."
                    : "Add the WhatsApp number above to get enquiries there. Until then they arrive in Leads and the bell only."}
                </span>
              </span>
            </label>
            <fieldset className="border-line space-y-3 border-t pt-4">
              <legend className="text-ink text-sm font-medium">Other links</legend>
              <p className="text-ink-muted text-caption">
                Anything else clients can follow, like Pinterest or a showreel. Up to 5.
              </p>
              {others.fields.map((f, i) => (
                <div key={f.id} className="grid gap-2 sm:grid-cols-[12rem_minmax(0,1fr)_auto] sm:items-start">
                  <Field
                    label={`Link ${i + 1} name`}
                    htmlFor={`other-${i}-label`}
                    error={errors.other_links?.[i]?.label?.message}
                  >
                    <Input
                      id={`other-${i}-label`}
                      placeholder="e.g. Pinterest"
                      {...form.register(`other_links.${i}.label`)}
                    />
                  </Field>
                  <Field
                    label={`Link ${i + 1} address`}
                    htmlFor={`other-${i}-url`}
                    error={errors.other_links?.[i]?.url?.message}
                  >
                    <Input
                      id={`other-${i}-url`}
                      type="url"
                      placeholder="e.g. https://pinterest.com/yourstudio"
                      {...form.register(`other_links.${i}.url`)}
                    />
                  </Field>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="sm:mt-6"
                    aria-label={`Remove link ${i + 1}`}
                    onClick={() => others.remove(i)}
                  >
                    <X className="size-4" aria-hidden />
                  </Button>
                </div>
              ))}
              {others.fields.length < 5 ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => others.append({ label: "", url: "" })}
                >
                  <Plus className="size-4" aria-hidden /> Add link
                </Button>
              ) : null}
            </fieldset>
            <FormActions>
              <p className="text-ink-muted text-caption mr-auto">
                Saves the studio details and contact links.
              </p>
              <Button
                type="submit"
                state={form.formState.isSubmitting ? "pending" : "idle"}
                disabled={form.formState.isSubmitting}
              >
                {form.formState.isSubmitting ? "Saving…" : "Save changes"}
              </Button>
            </FormActions>
          </Panel>
        </Section>
      </form>
    </>
  );
}
