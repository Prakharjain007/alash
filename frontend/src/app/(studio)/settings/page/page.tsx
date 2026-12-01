"use client";

import { ArrowDown, ArrowUp, Copy, ExternalLink, ImagePlus, Plus, QrCode, Trash2 } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { PageHeader } from "@/components/layout/page";
import { Field, FormActions, FormSection, FormSections } from "@/components/shared/form-layout";
import { SettingSwitch } from "@/components/shared/setting-row";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { useCan } from "@/features/auth/me-context";
import { useServices } from "@/features/packages/api";
import {
  VIA_LABEL,
  channelLink,
  uploadPagePhoto,
  useSaveStudioPage,
  useStudioPage,
  type Via,
} from "@/features/profile/api";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { formatPaise } from "@/lib/format";

type Photo = { key: string; caption: string; url: string };
type Review = { name: string; event: string; text: string; rating: string };
type Slot = Required<S["TimeSlot"]>;
type Draft = Omit<
  S["StudioPageIn"],
  "photos" | "reviews" | "headline" | "about" | "service_area" | "slots"
> & {
  headline: string;
  about: string;
  service_area: string;
  photos: Photo[];
  reviews: Review[];
  slots: Slot[];
};

const CHANNELS: Via[] = ["instagram", "whatsapp", "facebook", "google", "website", "qr", "direct", "other"];
const ACCEPT = "image/jpeg,image/png,image/webp";

function draftFrom(p: S["StudioPageOut"]): Draft {
  return {
    slug: p.slug,
    published: p.published,
    headline: p.headline ?? "",
    about: p.about ?? "",
    service_area: p.service_area ?? "",
    service_ids: p.service_ids,
    show_prices: p.show_prices,
    show_availability: p.show_availability,
    daily_capacity: p.daily_capacity,
    slots: p.slots.map((x) => ({ ...x, capacity: x.capacity ?? 1 })),
    photos: p.photos.map((ph) => ({ key: ph.key, caption: ph.caption ?? "", url: ph.url })),
    reviews: p.reviews.map((r) => ({
      name: r.name,
      event: r.event ?? "",
      text: r.text,
      rating: r.rating ? String(r.rating) : "",
    })),
  };
}

function move<T>(list: T[], from: number, to: number): T[] {
  if (to < 0 || to >= list.length) return list;
  const next = [...list];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item as T);
  return next;
}

function copy(text: string, what: string) {
  navigator.clipboard
    .writeText(text)
    .then(() => toast.success(`${what} copied`))
    .catch(() => toast.error("Couldn't copy. Select the text and copy it instead."));
}

function Editor({ page, readOnly }: { page: S["StudioPageOut"]; readOnly: boolean }) {
  const [d, setD] = useState<Draft>(() => draftFrom(page));
  const [uploading, setUploading] = useState(false);
  const save = useSaveStudioPage();
  const services = useServices();
  const fileInput = useRef<HTMLInputElement>(null);
  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setD((prev) => ({ ...prev, [key]: value }));
  const embed = `<iframe src="${page.url}/embed" title="Enquire" style="width:100%;max-width:560px;height:760px;border:0"></iframe>`;

  async function addPhotos(files: FileList | null) {
    if (!files?.length) return;
    const room = 12 - d.photos.length;
    const chosen = [...files].slice(0, Math.max(room, 0));
    if (chosen.length < files.length) toast.message("The page holds 12 photos; extra ones were left out.");
    setUploading(true);
    try {
      for (const file of chosen) {
        if (file.size > 5 * 1024 * 1024) {
          toast.error(`${file.name} is over 5 MB.`);
          continue;
        }
        const key = await uploadPagePhoto(file);
        const url = URL.createObjectURL(file);
        setD((prev) => ({ ...prev, photos: [...prev.photos, { key, caption: "", url }] }));
      }
    } catch {
      toast.error("A photo didn't upload. Try again.");
    } finally {
      setUploading(false);
      if (fileInput.current) fileInput.current.value = "";
    }
  }

  async function onSave() {
    try {
      const saved = await save.mutateAsync({
        ...d,
        headline: d.headline.trim() || null,
        about: d.about.trim() || null,
        service_area: d.service_area.trim() || null,
        slots: d.slots.map((x) => ({ ...x, name: x.name.trim() || "Slot" })),
        photos: d.photos.map((ph) => ({ key: ph.key, caption: ph.caption.trim() || null })),
        reviews: d.reviews
          .filter((r) => r.name.trim() && r.text.trim())
          .map((r) => ({
            name: r.name.trim(),
            event: r.event.trim() || null,
            text: r.text.trim(),
            rating: r.rating ? Number(r.rating) : null,
          })),
      });
      setD(draftFrom(saved));
      toast.success(saved.published ? "Studio page saved and live" : "Studio page saved");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't save the page.");
    }
  }

  const live = page.published;
  const priced = services.data ?? [];

  return (
    <FormSections>
      <FormSection
        title="Address and status"
        description="Your page lives at this address. Nobody can open it until you publish it."
      >
        <Field
          label="Page address"
          htmlFor="slug"
          hint="Small letters, numbers and hyphens, 3 to 40 characters"
        >
          <div className="flex items-center gap-2">
            <span className="text-ink-muted hidden text-sm sm:inline">{page.url.replace(/[^/]+$/, "")}</span>
            <Input
              id="slug"
              value={d.slug}
              disabled={readOnly}
              maxLength={40}
              onChange={(e) => set("slug", e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))}
            />
          </div>
        </Field>
        <SettingSwitch
          label="Published"
          help="When on, anyone with the link can see the page and send an enquiry."
          checked={d.published}
          disabled={readOnly}
          onChange={(v) => set("published", v)}
        />
        {live ? (
          <div className="flex flex-wrap gap-2">
            <a
              href={page.url}
              target="_blank"
              rel="noopener"
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              <ExternalLink data-icon="inline-start" aria-hidden /> View page
            </a>
            <Button type="button" variant="ghost" size="sm" onClick={() => copy(page.url, "Link")}>
              <Copy data-icon="inline-start" aria-hidden /> Copy link
            </Button>
          </div>
        ) : null}
      </FormSection>

      <FormSection
        title="About"
        description="A short line under your name, then a few sentences about how you work."
      >
        <Field label="Headline" htmlFor="headline" hint="For example: Candid wedding photography in Jaipur">
          <Input
            id="headline"
            value={d.headline}
            maxLength={120}
            disabled={readOnly}
            onChange={(e) => set("headline", e.target.value)}
          />
        </Field>
        <Field label="About your studio" htmlFor="about">
          <Textarea
            id="about"
            rows={6}
            maxLength={2000}
            value={d.about}
            disabled={readOnly}
            onChange={(e) => set("about", e.target.value)}
          />
        </Field>
        <Field
          label="Where you work"
          htmlFor="area"
          hint="Cities or regions, e.g. Jaipur, Udaipur and destination weddings"
        >
          <Input
            id="area"
            value={d.service_area}
            maxLength={200}
            disabled={readOnly}
            onChange={(e) => set("service_area", e.target.value)}
          />
        </Field>
      </FormSection>

      <FormSection
        title="Services"
        description="Lines from your price list to show. Visitors can pick one when they enquire."
      >
        {priced.length === 0 ? (
          <p className="text-ink-soft text-sm">
            Your price list is empty. Add services in Settings, Price list, then choose them here.
          </p>
        ) : (
          <ul className="space-y-2">
            {priced.map((s) => {
              const id = `svc-${s.id}`;
              const on = d.service_ids.includes(s.id);
              return (
                <li key={s.id} className="flex items-center gap-3">
                  <Checkbox
                    id={id}
                    checked={on}
                    disabled={readOnly || (!on && d.service_ids.length >= 30)}
                    onCheckedChange={(v) =>
                      set(
                        "service_ids",
                        v ? [...d.service_ids, s.id] : d.service_ids.filter((x) => x !== s.id),
                      )
                    }
                  />
                  <label htmlFor={id} className="text-ink flex-1 text-sm">
                    {s.name}
                  </label>
                  {s.price_paise !== null ? (
                    <span className="text-ink-soft text-sm tabular-nums">{formatPaise(s.price_paise)}</span>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
        <SettingSwitch
          label="Show prices"
          help="Off: visitors see the services without prices and ask you for a quotation."
          checked={d.show_prices}
          disabled={readOnly}
          onChange={(v) => set("show_prices", v)}
        />
      </FormSection>

      <FormSection
        title="Availability"
        description="The enquiry form greys out dates you're already booked. Visitors see only the date, never whose event it is."
      >
        <SettingSwitch
          label="Show booked dates"
          checked={d.show_availability}
          disabled={readOnly}
          onChange={(v) => set("show_availability", v)}
        />
        <Field
          label="Weddings you can take on one day"
          htmlFor="capacity"
          hint="A date is full once this many bookings (queries included) fall on it."
        >
          <Input
            id="capacity"
            type="number"
            min={1}
            max={20}
            className="w-28"
            value={d.daily_capacity}
            disabled={readOnly || !d.show_availability || d.slots.length > 0}
            onChange={(e) => set("daily_capacity", Math.min(20, Math.max(1, Number(e.target.value) || 1)))}
          />
        </Field>
        <fieldset className="space-y-3">
          <legend className="text-ink text-sm font-medium">Time slots</legend>
          <p className="text-ink-muted text-caption">
            Optional. With slots, visitors pick a time too, and a day stays open while any slot is free (for
            example a morning haldi and an evening sangeet). A function without a start time takes the whole
            day. An end before the start runs past midnight.
          </p>
          {d.slots.map((s, i) => {
            const upd = (patch: Partial<Slot>) =>
              set(
                "slots",
                d.slots.map((x, j) => (j === i ? { ...x, ...patch } : x)),
              );
            return (
              <div
                key={s.id}
                className="border-line grid gap-3 rounded-lg border p-3 sm:grid-cols-[1fr_7rem_7rem_6rem_auto]"
              >
                <Field label="Name" htmlFor={`slot-name-${s.id}`}>
                  <Input
                    id={`slot-name-${s.id}`}
                    value={s.name}
                    maxLength={40}
                    disabled={readOnly}
                    onChange={(e) => upd({ name: e.target.value })}
                  />
                </Field>
                <Field label="From" htmlFor={`slot-start-${s.id}`}>
                  <Input
                    id={`slot-start-${s.id}`}
                    type="time"
                    value={s.start}
                    disabled={readOnly}
                    onChange={(e) => upd({ start: e.target.value })}
                  />
                </Field>
                <Field label="To" htmlFor={`slot-end-${s.id}`}>
                  <Input
                    id={`slot-end-${s.id}`}
                    type="time"
                    value={s.end}
                    disabled={readOnly}
                    onChange={(e) => upd({ end: e.target.value })}
                  />
                </Field>
                <Field label="Bookings" htmlFor={`slot-cap-${s.id}`}>
                  <Input
                    id={`slot-cap-${s.id}`}
                    type="number"
                    min={1}
                    max={20}
                    value={s.capacity ?? 1}
                    disabled={readOnly}
                    onChange={(e) =>
                      upd({ capacity: Math.min(20, Math.max(1, Number(e.target.value) || 1)) })
                    }
                  />
                </Field>
                {readOnly ? null : (
                  <div className="flex items-end">
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Remove ${s.name || "slot"}`}
                      onClick={() =>
                        set(
                          "slots",
                          d.slots.filter((_, j) => j !== i),
                        )
                      }
                    >
                      <Trash2 aria-hidden />
                    </Button>
                  </div>
                )}
              </div>
            );
          })}
          {readOnly || d.slots.length >= 8 ? null : (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() =>
                set("slots", [
                  ...d.slots,
                  d.slots.length === 0
                    ? { id: "morning", name: "Morning", start: "07:00", end: "13:00", capacity: 1 }
                    : d.slots.length === 1
                      ? { id: "evening", name: "Evening", start: "18:00", end: "23:59", capacity: 1 }
                      : {
                          id: `slot-${Date.now().toString(36)}`,
                          name: "",
                          start: "10:00",
                          end: "14:00",
                          capacity: 1,
                        },
                ])
              }
            >
              <Plus data-icon="inline-start" aria-hidden /> Add a time slot
            </Button>
          )}
        </fieldset>
      </FormSection>

      <FormSection
        title="Photos"
        description="Up to 12 of your best photos, in the order you want them shown."
      >
        {d.photos.length ? (
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {d.photos.map((ph, i) => (
              <li key={ph.key} className="border-line space-y-2 rounded-lg border p-2">
                {/* eslint-disable-next-line @next/next/no-img-element -- signed URL or a local preview */}
                <img
                  src={ph.url}
                  alt={ph.caption || `Photo ${i + 1}`}
                  className="aspect-[4/3] w-full rounded-md object-cover"
                />
                <Input
                  aria-label={`Caption for photo ${i + 1}`}
                  placeholder="Caption"
                  value={ph.caption}
                  maxLength={120}
                  disabled={readOnly}
                  onChange={(e) =>
                    set(
                      "photos",
                      d.photos.map((x, j) => (j === i ? { ...x, caption: e.target.value } : x)),
                    )
                  }
                />
                {readOnly ? null : (
                  <div className="flex justify-end gap-1">
                    <Button
                      type="button"
                      size="icon-sm"
                      variant="ghost"
                      aria-label={`Move photo ${i + 1} earlier`}
                      disabled={i === 0}
                      onClick={() => set("photos", move(d.photos, i, i - 1))}
                    >
                      <ArrowUp aria-hidden />
                    </Button>
                    <Button
                      type="button"
                      size="icon-sm"
                      variant="ghost"
                      aria-label={`Move photo ${i + 1} later`}
                      disabled={i === d.photos.length - 1}
                      onClick={() => set("photos", move(d.photos, i, i + 1))}
                    >
                      <ArrowDown aria-hidden />
                    </Button>
                    <Button
                      type="button"
                      size="icon-sm"
                      variant="ghost"
                      aria-label={`Remove photo ${i + 1}`}
                      onClick={() =>
                        set(
                          "photos",
                          d.photos.filter((_, j) => j !== i),
                        )
                      }
                    >
                      <Trash2 aria-hidden />
                    </Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-ink-soft text-sm">No photos yet.</p>
        )}
        {readOnly ? null : (
          <>
            <input
              ref={fileInput}
              type="file"
              accept={ACCEPT}
              multiple
              className="sr-only"
              id="page-photos"
              onChange={(e) => addPhotos(e.target.files)}
            />
            <Button
              type="button"
              variant="outline"
              disabled={uploading || d.photos.length >= 12}
              onClick={() => fileInput.current?.click()}
            >
              <ImagePlus data-icon="inline-start" aria-hidden />
              {uploading ? "Uploading…" : "Add photos"}
            </Button>
            <p className="text-ink-muted text-caption">
              JPG, PNG or WebP, up to 5 MB each. Use photos your clients agreed you may show.
            </p>
          </>
        )}
      </FormSection>

      <FormSection
        title="Reviews"
        description="Words from past clients, shown on the page. Add only real reviews you have their permission to show."
      >
        <ul className="space-y-4">
          {d.reviews.map((r, i) => {
            const upd = (patch: Partial<Review>) =>
              set(
                "reviews",
                d.reviews.map((x, j) => (j === i ? { ...x, ...patch } : x)),
              );
            return (
              <li key={i} className="border-line space-y-3 rounded-lg border p-4">
                <div className="grid gap-3 sm:grid-cols-[1fr_1fr_8rem]">
                  <Field label="Name" htmlFor={`rv-name-${i}`}>
                    <Input
                      id={`rv-name-${i}`}
                      value={r.name}
                      maxLength={80}
                      disabled={readOnly}
                      onChange={(e) => upd({ name: e.target.value })}
                    />
                  </Field>
                  <Field label="Event" htmlFor={`rv-event-${i}`}>
                    <Input
                      id={`rv-event-${i}`}
                      placeholder="Wedding, Udaipur 2026"
                      value={r.event}
                      maxLength={120}
                      disabled={readOnly}
                      onChange={(e) => upd({ event: e.target.value })}
                    />
                  </Field>
                  <Field label="Stars" htmlFor={`rv-rating-${i}`}>
                    <NativeSelect
                      id={`rv-rating-${i}`}
                      value={r.rating}
                      disabled={readOnly}
                      onChange={(e) => upd({ rating: e.target.value })}
                    >
                      <option value="">None</option>
                      {[5, 4, 3, 2, 1].map((n) => (
                        <option key={n} value={String(n)}>
                          {n}
                        </option>
                      ))}
                    </NativeSelect>
                  </Field>
                </div>
                <Field label="Review" htmlFor={`rv-text-${i}`}>
                  <Textarea
                    id={`rv-text-${i}`}
                    rows={3}
                    maxLength={600}
                    value={r.text}
                    disabled={readOnly}
                    onChange={(e) => upd({ text: e.target.value })}
                  />
                </Field>
                {readOnly ? null : (
                  <div className="flex justify-end">
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        set(
                          "reviews",
                          d.reviews.filter((_, j) => j !== i),
                        )
                      }
                    >
                      <Trash2 data-icon="inline-start" aria-hidden /> Remove review
                    </Button>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
        {readOnly || d.reviews.length >= 12 ? null : (
          <Button
            type="button"
            variant="outline"
            onClick={() => set("reviews", [...d.reviews, { name: "", event: "", text: "", rating: "5" }])}
          >
            <Plus data-icon="inline-start" aria-hidden /> Add a review
          </Button>
        )}
      </FormSection>

      <FormSection
        title="Links for each channel"
        description="Share a different link on each channel. Leads shows which one brought each enquiry."
      >
        {!live ? (
          <p className="text-ink-soft text-sm">Publish the page to share it.</p>
        ) : (
          <>
            <ul className="divide-line divide-y">
              {CHANNELS.map((via) => {
                const link = channelLink(page.url, via);
                return (
                  <li key={via} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                    <div className="min-w-0">
                      <p className="text-ink text-sm font-medium">{VIA_LABEL[via]}</p>
                      <p className="text-ink-muted text-caption truncate">{link}</p>
                    </div>
                    <div className="flex gap-1">
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        aria-label={`Copy the ${VIA_LABEL[via]} link`}
                        onClick={() => copy(link, `${VIA_LABEL[via]} link`)}
                      >
                        <Copy data-icon="inline-start" aria-hidden /> Copy
                      </Button>
                      {via === "qr" ? (
                        <a
                          href="/api/v1/profile/qr.svg"
                          download
                          className={buttonVariants({ variant: "ghost", size: "sm" })}
                        >
                          <QrCode data-icon="inline-start" aria-hidden /> Download QR
                        </a>
                      ) : null}
                    </div>
                  </li>
                );
              })}
            </ul>
            <Field
              label="Enquiry form for your website"
              htmlFor="embed"
              hint="Paste this into your website. Enquiries from it show as Website form."
            >
              <Textarea id="embed" readOnly rows={3} value={embed} className="font-mono text-xs" />
            </Field>
            <Button type="button" variant="outline" size="sm" onClick={() => copy(embed, "Website code")}>
              <Copy data-icon="inline-start" aria-hidden /> Copy website code
            </Button>
          </>
        )}
      </FormSection>

      {readOnly ? null : (
        <FormActions>
          <Button type="button" disabled={save.isPending || uploading || d.slug.length < 3} onClick={onSave}>
            {save.isPending ? "Saving…" : "Save page"}
          </Button>
        </FormActions>
      )}
    </FormSections>
  );
}

/** Settings: the studio's public page, its share links per channel and the website form. */
export default function StudioPageSettings() {
  const page = useStudioPage();
  const can = useCan();
  return (
    <div className="space-y-section">
      <PageHeader
        title="Studio page"
        description="A one-page site with your work, services, reviews and an enquiry form. Enquiries land in Leads."
      />
      {page.isPending ? <RowsSkeleton /> : null}
      {page.isError ? <ErrorState error={page.error} onRetry={() => page.refetch()} /> : null}
      {page.data ? <Editor key={page.data.slug} page={page.data} readOnly={!can("studio.manage")} /> : null}
    </div>
  );
}
