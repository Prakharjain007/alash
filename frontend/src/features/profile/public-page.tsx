"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Globe, MapPin, Phone, Star } from "lucide-react";
import { useEffect, useRef, useState, type ComponentType } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import { DatePicker } from "@/components/shared/date-picker";
import { PhoneInput } from "@/components/shared/phone-input";
import { ErrorState, FieldError, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { VIA_LABEL, type Via } from "@/features/profile/api";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatPaise, whatsappLink } from "@/lib/format";
import { optionalMobile } from "@/lib/phone";
import { cn } from "@/lib/utils";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

type Page = S["PublicStudioPage"];

function viaFrom(raw: string | null | undefined, fallback: Via = "direct"): Via {
  return raw && raw in VIA_LABEL ? (raw as Via) : fallback;
}

function usePublicPage(slug: string) {
  return useQuery({
    queryKey: ["public-page", slug],
    queryFn: () => call(api.GET("/api/v1/p/{slug}", { params: { path: { slug } } })),
    retry: false,
    staleTime: 5 * 60_000,
  });
}

function track(slug: string, via: Via, kind: "open" | "start") {
  // Counting is best effort: a blocked or failed call never gets in the visitor's way.
  void api
    .POST("/api/v1/p/{slug}/track", { params: { path: { slug } }, body: { via, kind } })
    .catch(() => {});
}

const schema = z
  .object({
    name: z.string().trim().min(1, "Enter your name").max(120),
    phone: optionalMobile,
    email: z.union([z.literal(""), z.email("Enter a valid email")]),
    service: z.string(),
    event_date: z.string(),
    message: z.string().max(2000),
    slot_id: z.string(),
    consent: z.boolean().refine((v) => v, "Tick this so the studio may contact you"),
  })
  .refine((v) => v.phone || v.email, { message: "Add a mobile number or email", path: ["phone"] });
type Values = z.infer<typeof schema>;

/** The enquiry form: on the studio page and, on its own, inside a studio's website. */
export function EnquiryForm({ page, via, compact = false }: { page: Page; via: Via; compact?: boolean }) {
  const [sent, setSent] = useState(false);
  const started = useRef(false);
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: "",
      phone: "",
      email: "",
      service: "",
      event_date: "",
      message: "",
      slot_id: "",
      consent: false,
    },
  });
  const busy = new Set(page.busy_dates);
  const date = useWatch({ control: form.control, name: "event_date" });
  const slotId = useWatch({ control: form.control, name: "slot_id" });
  const slots = page.slots ?? [];
  const takenSlots = new Set(date ? (page.slot_busy?.[date] ?? []) : []);
  const onSubmit = form.handleSubmit(async (v) => {
    if (v.event_date && busy.has(v.event_date)) {
      form.setError("event_date", { message: "That date is already booked. Choose another date." });
      return;
    }
    if (v.slot_id && takenSlots.has(v.slot_id)) {
      form.setError("slot_id", { message: "That time is already booked that day. Choose another time." });
      return;
    }
    try {
      await call(
        api.POST("/api/v1/p/{slug}/enquire", {
          params: { path: { slug: page.slug } },
          body: {
            name: v.name,
            phone: v.phone || null,
            email: v.email || null,
            service: v.service || null,
            event_date: v.event_date || null,
            message: v.message || null,
            slot_id: v.slot_id || null,
            via,
            consent: v.consent,
          },
        }),
      );
      setSent(true);
    } catch (e) {
      if (e instanceof ApiError && e.code === "date_booked") {
        form.setError("event_date", { message: e.message });
        return;
      }
      if (e instanceof ApiError && e.code === "slot_booked") {
        form.setError("slot_id", { message: e.message });
        return;
      }
      form.setError("root", {
        message:
          e instanceof ApiError
            ? (Object.values(e.fieldErrors())[0] ?? e.message)
            : "Couldn't send. Try again.",
      });
    }
  });

  if (sent)
    return (
      <div role="status" className="space-y-2 py-6 text-center">
        <CheckCircle2 className="text-success mx-auto size-8" aria-hidden />
        <p className="text-subsection text-ink font-semibold">
          Thank you. Your enquiry is with {page.studio_name}.
        </p>
        <p className="text-ink-soft text-sm">They&apos;ll reply on the number or email you gave.</p>
      </div>
    );

  return (
    <form
      onSubmit={onSubmit}
      noValidate
      className="space-y-4"
      onFocusCapture={() => {
        if (!started.current) {
          started.current = true;
          track(page.slug, via, "start");
        }
      }}
    >
      <div className={cn("grid gap-4", !compact && "sm:grid-cols-2")}>
        <div>
          <Label htmlFor="enq-name">Your name</Label>
          <Input id="enq-name" className="h-11" autoComplete="name" {...form.register("name")} />
          <FieldError message={form.formState.errors.name?.message} />
        </div>
        <div>
          <Label htmlFor="enq-phone">Mobile</Label>
          <PhoneInput id="enq-phone" {...form.register("phone")} />
          <FieldError message={form.formState.errors.phone?.message} />
        </div>
        <div>
          <Label htmlFor="enq-email">Email</Label>
          <Input
            id="enq-email"
            className="h-11"
            type="email"
            autoComplete="email"
            {...form.register("email")}
          />
          <FieldError message={form.formState.errors.email?.message} />
        </div>
        {page.services.length ? (
          <div>
            <Label htmlFor="enq-service">What do you need?</Label>
            <NativeSelect id="enq-service" className="h-11" {...form.register("service")}>
              <option value="">Not sure yet</option>
              {page.services.map((s) => (
                <option key={s.id} value={s.name}>
                  {s.name}
                </option>
              ))}
            </NativeSelect>
          </div>
        ) : null}
        <div className={cn(!compact && page.services.length > 0 && "sm:col-span-2")}>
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
                unavailable={page.busy_dates}
                aria-describedby="enq-date-hint"
              />
            )}
          />
          {date && busy.has(date) ? (
            <p className="text-warning text-caption mt-1" role="status">
              {formatDate(date)} is already booked. Choose another date, or leave the date empty and ask in
              your message.
            </p>
          ) : (
            <p id="enq-date-hint" className="text-ink-muted text-caption mt-1">
              {page.busy_dates.length ? "Booked dates are greyed out in the calendar." : " "}
            </p>
          )}
          <FieldError message={form.formState.errors.event_date?.message} />
        </div>
        {slots.length ? (
          <fieldset className={cn(!compact && "sm:col-span-2")}>
            <legend className="text-ink mb-1.5 text-sm font-medium">Time</legend>
            <div className="flex flex-wrap gap-2">
              {slots.map((slot) => {
                const taken = takenSlots.has(slot.id);
                const on = slotId === slot.id;
                return (
                  <button
                    key={slot.id}
                    type="button"
                    aria-pressed={on}
                    disabled={taken}
                    onClick={() => form.setValue("slot_id", on ? "" : slot.id)}
                    className={cn(
                      "h-11 rounded-lg border px-4 text-sm disabled:cursor-not-allowed disabled:opacity-50",
                      on ? "border-oxblood bg-oxblood text-paper" : "border-line-strong bg-surface text-ink",
                    )}
                  >
                    {slot.name}{" "}
                    <span className={cn("tabular-nums", on ? "text-paper/80" : "text-ink-soft")}>
                      {slot.start} to {slot.end}
                    </span>
                    {taken ? <span className="sr-only"> (booked that day)</span> : null}
                  </button>
                );
              })}
            </div>
            <p className="text-ink-muted text-caption mt-1">
              {takenSlots.size
                ? "Greyed-out times are booked that day."
                : "Optional: pick the part of the day."}
            </p>
            <FieldError message={form.formState.errors.slot_id?.message} />
          </fieldset>
        ) : null}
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
      <div className="flex items-start gap-3">
        <Controller
          control={form.control}
          name="consent"
          render={({ field }) => (
            <Checkbox
              id="enq-consent"
              className="mt-0.5"
              checked={field.value}
              onCheckedChange={(v) => field.onChange(v === true)}
            />
          )}
        />
        <label htmlFor="enq-consent" className="text-ink-soft text-sm">
          {page.studio_name} may contact me about this enquiry on the number or email above. My details are
          used only for this.
        </label>
      </div>
      <FieldError message={form.formState.errors.consent?.message} />
      {form.formState.errors.root?.message ? (
        <p role="alert" className="text-danger text-sm">
          {form.formState.errors.root.message}
        </p>
      ) : null}
      <Button
        type="submit"
        className="h-11 w-full sm:w-auto"
        state={form.formState.isSubmitting ? "pending" : "idle"}
        disabled={form.formState.isSubmitting}
      >
        {form.formState.isSubmitting ? "Sending…" : "Send enquiry"}
      </Button>
    </form>
  );
}

function Contacts({ page }: { page: Page }) {
  const links: { href: string; label: string; icon: ComponentType<{ className?: string }> }[] = [];
  if (page.whatsapp)
    links.push({
      href: whatsappLink(page.whatsapp, `Hi ${page.studio_name}, I saw your page.`),
      label: "WhatsApp",
      icon: WhatsAppIcon,
    });
  if (page.phone) links.push({ href: `tel:${page.phone}`, label: "Call", icon: Phone });
  if (page.instagram) links.push({ href: page.instagram, label: "Instagram", icon: Globe });
  if (page.website) links.push({ href: page.website, label: "Website", icon: Globe });
  if (!links.length) return null;
  return (
    <div className="flex flex-wrap gap-2">
      {links.map((l) => (
        <a
          key={l.label}
          href={l.href}
          target={l.href.startsWith("tel:") ? undefined : "_blank"}
          rel="noopener"
          className={cn(buttonVariants({ variant: "outline" }), "h-11")}
        >
          <l.icon data-icon="inline-start" aria-hidden /> {l.label}
        </a>
      ))}
    </div>
  );
}

/** The studio's public page: who they are, their work, services, reviews and the enquiry form. */
export function StudioPublicPage({ slug, channel }: { slug: string; channel?: string }) {
  const via = viaFrom(channel);
  const page = usePublicPage(slug);
  useEffect(() => {
    if (page.isSuccess) track(slug, via, "open");
  }, [page.isSuccess, slug, via]);

  if (page.isPending)
    return (
      <main id="main" tabIndex={-1} className="bg-paper min-h-dvh px-4 py-10">
        <div className="mx-auto max-w-3xl">
          <RowsSkeleton rows={4} />
        </div>
      </main>
    );
  if (page.isError)
    return (
      <main id="main" tabIndex={-1} className="bg-paper min-h-dvh px-4 py-10">
        <div className="mx-auto max-w-lg">
          <ErrorState error={page.error} />
        </div>
      </main>
    );
  const p = page.data;
  return (
    <main id="main" tabIndex={-1} className="bg-paper text-ink min-h-dvh pb-16">
      <div aria-hidden className="h-1 w-full" style={{ background: p.brand_color ?? "var(--c-oxblood)" }} />
      <div className="mx-auto w-full max-w-4xl space-y-12 px-4 pt-8 sm:px-6 sm:pt-12">
        <header className="space-y-4">
          <div className="flex items-center gap-4">
            {p.logo_url ? (
              // eslint-disable-next-line @next/next/no-img-element -- signed logo URL
              <img
                src={p.logo_url}
                alt=""
                className="border-line size-16 rounded-xl border bg-white object-contain p-1"
              />
            ) : null}
            <div className="min-w-0">
              <h1 className="text-title font-semibold text-balance">{p.studio_name}</h1>
              {p.headline ? <p className="text-ink-soft">{p.headline}</p> : null}
            </div>
          </div>
          {p.service_area || p.city ? (
            <p className="text-ink-soft flex items-center gap-1.5 text-sm">
              <MapPin className="size-4 shrink-0" aria-hidden /> {p.service_area || p.city}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-2">
            <a href="#enquire" className={cn(buttonVariants(), "h-11")}>
              Check your date
            </a>
            <Contacts page={p} />
          </div>
        </header>

        {p.photos.length ? (
          <section aria-label="Our work">
            <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {p.photos.map((ph, i) => (
                <li key={ph.url} className={cn(i === 0 && "col-span-2 row-span-2")}>
                  <figure className="h-full">
                    {/* eslint-disable-next-line @next/next/no-img-element -- signed URL */}
                    <img
                      src={ph.url}
                      alt={ph.caption ?? `Work by ${p.studio_name}`}
                      loading={i < 3 ? "eager" : "lazy"}
                      decoding="async"
                      className="aspect-[4/3] h-full w-full rounded-lg object-cover"
                    />
                    {ph.caption ? (
                      <figcaption className="text-ink-muted text-caption mt-1">{ph.caption}</figcaption>
                    ) : null}
                  </figure>
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        {p.about ? (
          <section aria-labelledby="about" className="max-w-2xl space-y-3">
            <h2 id="about" className="text-section font-semibold">
              About us
            </h2>
            <p className="text-ink-soft whitespace-pre-line">{p.about}</p>
          </section>
        ) : null}

        {p.services.length ? (
          <section aria-labelledby="services" className="space-y-3">
            <h2 id="services" className="text-section font-semibold">
              Services
            </h2>
            <ul className="bg-surface border-line shadow-card divide-line divide-y rounded-2xl border">
              {p.services.map((s) => (
                <li key={s.id} className="flex items-center justify-between gap-4 px-5 py-3.5">
                  <span className="text-ink text-sm font-medium">{s.name}</span>
                  {s.price_paise !== null ? (
                    <span className="text-ink-soft text-sm tabular-nums">
                      {formatPaise(s.price_paise)}
                      {s.unit ? ` ${s.unit}` : ""}
                    </span>
                  ) : null}
                </li>
              ))}
            </ul>
            {p.services.every((s) => s.price_paise === null) ? (
              <p className="text-ink-muted text-caption">Send an enquiry for a quotation.</p>
            ) : null}
          </section>
        ) : null}

        {p.reviews.length ? (
          <section aria-labelledby="reviews" className="space-y-3">
            <h2 id="reviews" className="text-section font-semibold">
              What clients say
            </h2>
            <ul className="grid gap-3 sm:grid-cols-2">
              {p.reviews.map((r, i) => (
                <li key={i} className="bg-surface border-line shadow-card space-y-2 rounded-2xl border p-5">
                  {r.rating ? (
                    <p className="flex gap-0.5" aria-label={`${r.rating} out of 5 stars`}>
                      {Array.from({ length: r.rating }, (_, n) => (
                        <Star key={n} className="fill-champagne text-champagne size-4" aria-hidden />
                      ))}
                    </p>
                  ) : null}
                  <blockquote className="text-ink text-sm">{r.text}</blockquote>
                  <p className="text-ink-soft text-caption">
                    {r.name}
                    {r.event ? `, ${r.event}` : ""}
                  </p>
                </li>
              ))}
            </ul>
            {p.google_review_url ? (
              <a
                href={p.google_review_url}
                target="_blank"
                rel="noopener"
                className="text-burgundy text-sm hover:underline"
              >
                More reviews on Google
              </a>
            ) : null}
          </section>
        ) : null}

        <section
          id="enquire"
          aria-labelledby="enquire-title"
          className="bg-surface border-line shadow-card scroll-mt-6 space-y-4 rounded-2xl border p-5 sm:p-8"
        >
          <div className="space-y-1">
            <h2 id="enquire-title" className="text-section font-semibold">
              Tell us about your event
            </h2>
            <p className="text-ink-soft text-sm">
              Share your date and what you need. We&apos;ll get back to you.
            </p>
          </div>
          <EnquiryForm page={p} via={via} />
        </section>
        {p.white_label ? null : (
          <footer className="text-ink-muted text-caption">Made with Studio Slate</footer>
        )}
      </div>
    </main>
  );
}

/** Just the enquiry form, for a studio's own website (in an iframe). */
export function EmbeddedEnquiry({ slug }: { slug: string }) {
  const page = usePublicPage(slug);
  useEffect(() => {
    if (page.isSuccess) track(slug, "embed", "open");
  }, [page.isSuccess, slug]);
  return (
    <main id="main" tabIndex={-1} className="bg-surface text-ink min-h-dvh p-4">
      {page.isPending ? <RowsSkeleton rows={4} /> : null}
      {page.isError ? <ErrorState error={page.error} /> : null}
      {page.data ? (
        <div className="space-y-4">
          <h1 className="text-section font-semibold">Enquire with {page.data.studio_name}</h1>
          <EnquiryForm page={page.data} via="embed" compact />
        </div>
      ) : null}
    </main>
  );
}
