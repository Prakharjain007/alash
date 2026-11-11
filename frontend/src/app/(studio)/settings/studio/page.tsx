"use client";

import { AtSign, Building2, Image } from "lucide-react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { Field, FormActions } from "@/components/shared/form-layout";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { LogoUpload } from "@/features/studio/logo-upload";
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
  facebook: url,
  youtube: url,
});
type Values = z.infer<typeof schema>;
type FieldDef = { name: keyof Values; label: string; type?: string; wide?: boolean; placeholder?: string };
const CONTACT: FieldDef[] = [
  { name: "phone", label: "Studio mobile", type: "tel" },
  { name: "email", label: "Studio email", type: "email" },
  { name: "address", label: "Address", wide: true },
  { name: "city", label: "City" },
];
const LINKS: FieldDef[] = [
  { name: "website", label: "Website", type: "url", placeholder: "https://" },
  { name: "instagram", label: "Instagram", type: "url", placeholder: "https://instagram.com/…" },
  { name: "facebook", label: "Facebook", type: "url", placeholder: "https://facebook.com/…" },
  { name: "youtube", label: "YouTube", type: "url", placeholder: "https://youtube.com/…" },
];

export default function StudioSettingsPage() {
  const qc = useQueryClient();
  const studio = useStudio();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<Values>({ resolver: zodResolver(schema) });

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
      facebook: s.facebook ?? "",
      youtube: s.youtube ?? "",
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
            facebook: blank(v.facebook),
            youtube: blank(v.youtube),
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
      label={f.label}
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
        title="Studio profile"
        description="Your studio's name, logo and contact details. Clients see them on galleries, quotes and invoices."
      />

      <Section icon={Image} id="logo" title="Logo" description="Saved as soon as it uploads.">
        <Panel>
          <LogoUpload
            studio={studio.data}
            onUploaded={(s: S["StudioOut"]) => qc.setQueryData(keys.studio, s)}
          />
        </Panel>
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
            <FormActions>
              <p className="text-ink-muted text-caption mr-auto">
                Saves the studio details and contact links.
              </p>
              <Button type="submit" disabled={form.formState.isSubmitting}>
                {form.formState.isSubmitting ? "Saving…" : "Save changes"}
              </Button>
            </FormActions>
          </Panel>
        </Section>
      </form>
    </>
  );
}
