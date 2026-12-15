"use client";

import { useQuery } from "@tanstack/react-query";
import Image from "next/image";
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  CalendarClock,
  Check,
  ChevronDown,
  Hourglass,
  ImagePlus,
  Images,
  MapPin,
  MessageSquareReply,
  Plus,
  Trash2,
  Type,
  Upload,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";

import { DatePicker } from "@/components/shared/date-picker";
import { Field } from "@/components/shared/form-layout";
import { ErrorState } from "@/components/shared/states";
import { TimePicker } from "@/components/shared/time-picker";
import { TONE_TILE, type Tone } from "@/components/shared/tone";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

import {
  INVITATION_PHOTO_LIMIT,
  SECTION_INFO,
  SECTION_LIMIT,
  SINGLE_KINDS,
  SITE_PHOTO_LIMIT,
  invitationPhotoUrl,
  inviteDate,
  inviteTemplates,
  newSection,
  sitePhotos,
  withSections,
  type Invite,
  type Section,
  type SectionKind,
} from "./invite-data";

export async function invitationApi(path: string, method = "GET", body?: object | FormData) {
  const token = document.cookie
    .split("; ")
    .find((cookie) => cookie.startsWith("csrf_token="))
    ?.slice(11);
  const response = await fetch("/api/v1/invitation-sites" + path, {
    method,
    cache: "no-store",
    headers: {
      ...(body && !(body instanceof FormData) && { "Content-Type": "application/json" }),
      ...(token && { "X-CSRF-Token": decodeURIComponent(token) }),
    },
    body: body instanceof FormData ? body : body && JSON.stringify(body),
  });
  if (!response.ok) throw new Error("The invitation request failed.");
  return response.json();
}

const KIND_LOOK: Record<SectionKind, { icon: LucideIcon; tone: Tone }> = {
  text: { icon: Type, tone: "brand" },
  photos: { icon: Images, tone: "peacock" },
  schedule: { icon: CalendarClock, tone: "brand" },
  venue: { icon: MapPin, tone: "info" },
  countdown: { icon: Hourglass, tone: "gold" },
  rsvp: { icon: MessageSquareReply, tone: "success" },
};
const schedulePresets = ["Haldi", "Mehendi", "Sangeet", "Muhurtham", "Reception"];

/** A date with an optional time: a function without a fixed time shows the date alone. */
export function EventDate({
  id,
  value,
  onChange,
  optional = false,
}: {
  id: string;
  value: string;
  onChange: (value: string) => void;
  optional?: boolean;
}) {
  const [day, time = ""] = value.split("T");
  return (
    <div className="grid grid-cols-[minmax(0,3fr)_minmax(0,2fr)] gap-3">
      <Field label="Date" htmlFor={id} required={!optional}>
        <DatePicker id={id} value={day} onChange={(d) => onChange(d ? d + (time ? "T" + time : "") : "")} />
      </Field>
      <Field label="Time (India)" htmlFor={id + "-time"}>
        <TimePicker
          id={id + "-time"}
          disabled={!day}
          value={time}
          onChange={(t) => onChange(day + (t ? "T" + t : ""))}
        />
      </Field>
    </div>
  );
}

/** The page step: the invitation's sections in order, each opening to its own editor. */
export function PageBuilder({
  uid,
  data,
  update,
  studio,
  onEditDetails,
}: {
  uid: string;
  data: Invite;
  update: (next: Invite) => void;
  studio: boolean;
  onEditDetails: () => void;
}) {
  const page = withSections(data);
  const { sections } = page;
  const [openId, setOpenId] = useState<string | null>(null);
  const photoCount = sitePhotos(page).length;
  const full = sections.length >= SECTION_LIMIT;

  const set = (next: Section[]) => update({ ...page, sections: next });
  const patch = (id: string, change: Partial<Section>) =>
    set(sections.map((section) => (section.id === id ? ({ ...section, ...change } as Section) : section)));
  function move(index: number, by: -1 | 1) {
    const next = [...sections];
    [next[index], next[index + by]] = [next[index + by], next[index]];
    set(next);
  }
  function add(kind: SectionKind) {
    const section = newSection(kind);
    set([...sections, section]);
    setOpenId(section.id);
  }
  const addable = (Object.keys(SECTION_INFO) as SectionKind[]).filter(
    (kind) => !(SINGLE_KINDS as readonly string[]).includes(kind) || !sections.some((s) => s.kind === kind),
  );

  return (
    <div className="space-y-5">
      <p className="text-ink-soft text-sm">
        Guests scroll through these sections in this order, under the cover. Empty sections stay hidden.
      </p>

      {sections.length === 0 ? (
        <p className="border-line text-ink-muted rounded-xl border border-dashed px-4 py-6 text-center text-sm">
          No sections yet. Guests see only the cover. Add a section below.
        </p>
      ) : (
        <ol className="space-y-2" aria-label="Invitation sections">
          {sections.map((section, index) => {
            const open = openId === section.id;
            const info = SECTION_INFO[section.kind];
            const { icon: Icon, tone } = KIND_LOOK[section.kind];
            const name = section.title.trim() || info.label;
            const panel = `${uid}-sec-${section.id}`;
            return (
              <li
                key={section.id}
                className={cn(
                  "bg-surface rounded-xl border transition-[border-color,box-shadow]",
                  open ? "border-burgundy/40 shadow-card" : "border-line",
                )}
              >
                <div className="flex items-center gap-1 py-2 pr-2 pl-3">
                  <button
                    type="button"
                    aria-expanded={open}
                    aria-controls={panel}
                    onClick={() => setOpenId(open ? null : section.id)}
                    className="focus-visible:ring-burgundy flex min-h-11 min-w-0 flex-1 items-center gap-3 rounded-lg text-left outline-none focus-visible:ring-2"
                  >
                    <span
                      aria-hidden
                      className={cn(
                        "flex size-9 shrink-0 items-center justify-center rounded-lg",
                        TONE_TILE[tone],
                      )}
                    >
                      <Icon className="size-4" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="text-ink block truncate text-sm font-semibold">{name}</span>
                      <span className="text-ink-muted block truncate text-xs">
                        {summary(section, page) || info.label}
                      </span>
                    </span>
                    <ChevronDown
                      aria-hidden
                      className={cn(
                        "text-ink-muted size-4 shrink-0 transition-transform",
                        open && "rotate-180",
                      )}
                    />
                  </button>
                  <Button
                    type="button"
                    size="icon-sm"
                    variant="ghost"
                    aria-label={`Move ${name} up`}
                    disabled={index === 0}
                    onClick={() => move(index, -1)}
                  >
                    <ArrowUp aria-hidden />
                  </Button>
                  <Button
                    type="button"
                    size="icon-sm"
                    variant="ghost"
                    aria-label={`Move ${name} down`}
                    disabled={index === sections.length - 1}
                    onClick={() => move(index, 1)}
                  >
                    <ArrowDown aria-hidden />
                  </Button>
                  <Button
                    type="button"
                    size="icon-sm"
                    variant="ghost"
                    aria-label={`Remove ${name}`}
                    onClick={() => set(sections.filter((s) => s.id !== section.id))}
                  >
                    <Trash2 aria-hidden />
                  </Button>
                </div>
                {open ? (
                  <div id={panel} className="border-line space-y-4 border-t px-4 pt-4 pb-5">
                    <Field
                      label="Heading"
                      htmlFor={`${panel}-title`}
                      hint="Shows above the section and in the guests' section menu. Leave empty for none."
                    >
                      <Input
                        id={`${panel}-title`}
                        maxLength={80}
                        value={section.title}
                        onChange={(event) => patch(section.id, { title: event.target.value })}
                      />
                    </Field>
                    <SectionEditor
                      panel={panel}
                      section={section}
                      page={page}
                      update={update}
                      patch={(change) => patch(section.id, change)}
                      studio={studio}
                      photoRoom={SITE_PHOTO_LIMIT - photoCount}
                      onEditDetails={onEditDetails}
                    />
                  </div>
                ) : null}
              </li>
            );
          })}
        </ol>
      )}

      <section aria-labelledby={`${uid}-add`} className="space-y-3">
        <h3 id={`${uid}-add`} className="text-subsection font-semibold">
          Add a section
        </h3>
        {full ? (
          <p className="text-ink-muted text-sm">An invitation can have up to {SECTION_LIMIT} sections.</p>
        ) : null}
        <ul className="grid gap-2 sm:grid-cols-2">
          {addable.map((kind) => {
            const { icon: Icon, tone } = KIND_LOOK[kind];
            return (
              <li key={kind}>
                <button
                  type="button"
                  disabled={full}
                  onClick={() => add(kind)}
                  className="border-line bg-surface hover:border-burgundy/50 hover:bg-champagne-subtle focus-visible:ring-burgundy flex w-full items-start gap-3 rounded-xl border p-3 text-left transition-colors outline-none focus-visible:ring-2 disabled:pointer-events-none disabled:opacity-50"
                >
                  <span
                    aria-hidden
                    className={cn(
                      "flex size-8 shrink-0 items-center justify-center rounded-lg",
                      TONE_TILE[tone],
                    )}
                  >
                    <Icon className="size-4" />
                  </span>
                  <span className="min-w-0">
                    <span className="text-ink flex items-center gap-1 text-sm font-semibold">
                      <Plus className="size-3.5" aria-hidden />
                      {SECTION_INFO[kind].label}
                    </span>
                    <span className="text-ink-soft block text-xs">{SECTION_INFO[kind].hint}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      </section>
    </div>
  );
}

function summary(section: Section, page: Invite) {
  switch (section.kind) {
    case "text":
      return section.body.trim().split("\n")[0].slice(0, 80);
    case "photos":
      return section.photos.length
        ? `${section.photos.length} ${section.photos.length === 1 ? "photo" : "photos"} · ${section.layout === "grid" ? "grid" : "one under another"}`
        : "No photos yet";
    case "schedule": {
      const named = page.schedule.filter((event) => event.name.trim()).length;
      return named ? `${named} ${named === 1 ? "function" : "functions"}` : "No functions yet";
    }
    case "venue":
      return page.venue || "Add the venue in Details";
    case "countdown":
      return page.date ? `To ${inviteDate(page.date)}` : "Add the date in Details";
    case "rsvp":
      return section.deadline ? `Reply by ${inviteDate(section.deadline)}` : "Open until you remove it";
  }
}

function SectionEditor({
  panel,
  section,
  page,
  update,
  patch,
  studio,
  photoRoom,
  onEditDetails,
}: {
  panel: string;
  section: Section;
  page: Invite & { sections: Section[] };
  update: (next: Invite) => void;
  patch: (change: Partial<Section>) => void;
  studio: boolean;
  photoRoom: number;
  onEditDetails: () => void;
}) {
  const fromDetails = (text: string) => (
    <div className="bg-surface-sunken flex flex-wrap items-center justify-between gap-3 rounded-lg px-4 py-3">
      <p className="text-ink-soft text-sm">{text}</p>
      <Button type="button" size="sm" variant="outline" onClick={onEditDetails}>
        Edit details
      </Button>
    </div>
  );
  switch (section.kind) {
    case "text":
      return (
        <Field
          label="Text"
          htmlFor={`${panel}-body`}
          hint={`${section.body.length}/1500. Leave an empty line between paragraphs.`}
        >
          <Textarea
            id={`${panel}-body`}
            maxLength={1500}
            rows={6}
            value={section.body}
            onChange={(event) => patch({ body: event.target.value })}
          />
        </Field>
      );
    case "photos":
      return (
        <div className="space-y-4">
          <div role="group" aria-label="Photo layout" className="flex flex-wrap gap-2">
            {(
              [
                ["grid", "Grid"],
                ["stack", "One under another"],
              ] as const
            ).map(([value, label]) => (
              <Button
                key={value}
                type="button"
                size="sm"
                variant={section.layout === value ? "default" : "outline"}
                aria-pressed={section.layout === value}
                onClick={() => patch({ layout: value })}
              >
                {section.layout === value ? <Check aria-hidden /> : null}
                {label}
              </Button>
            ))}
          </div>
          <PhotoPicker
            uid={panel}
            value={section.photos}
            onChange={(photos) => patch({ photos })}
            limit={Math.min(INVITATION_PHOTO_LIMIT, section.photos.length + photoRoom)}
            bookingId={page.bookingId}
            studio={studio}
          />
        </div>
      );
    case "schedule":
      return <ScheduleEditor panel={panel} page={page} update={update} />;
    case "venue":
      return fromDetails(
        page.venue || page.address
          ? `Shows ${[page.venue, page.address].filter(Boolean).join(", ")}, with Maps and add-to-calendar links.`
          : "Add the venue and its address in Details, and this section shows them with a map link.",
      );
    case "countdown":
      return fromDetails(
        page.date
          ? `Counts down to ${inviteDate(page.date)}.`
          : "Add the date in Details, and this section counts down to it.",
      );
    case "rsvp":
      return (
        <div className="space-y-4">
          <p className="text-ink-soft text-sm">
            {studio
              ? "Replies are saved with the invitation. See them in Share, under Guest replies."
              : "Replies open WhatsApp to the number in Details, with the guest's answer filled in."}
          </p>
          {!studio && !page.phone.trim()
            ? fromDetails("Add your WhatsApp number in Details, or guests won't see this form.")
            : null}
          {(
            [
              ["askParty", "Ask how many are coming"],
              ["askNote", "Let guests leave a note"],
            ] as const
          ).map(([key, label]) => (
            <label key={key} className="flex items-center justify-between gap-3">
              <span className="text-ink text-sm font-medium">{label}</span>
              <Switch checked={section[key]} onCheckedChange={(checked) => patch({ [key]: checked })} />
            </label>
          ))}
          <Field
            label="Reply by"
            htmlFor={`${panel}-deadline`}
            hint="Optional. The form closes after this day. Leave empty to keep it open."
          >
            <DatePicker
              id={`${panel}-deadline`}
              value={section.deadline}
              onChange={(deadline) => patch({ deadline })}
            />
          </Field>
        </div>
      );
  }
}

/** The functions list; wedding websites also ask for each venue's address and a dress code. */
export function ScheduleEditor({
  panel,
  page,
  update,
  extended = false,
}: {
  panel: string;
  page: Invite;
  update: (next: Invite) => void;
  extended?: boolean;
}) {
  const full = page.schedule.length >= 8;
  const addFunction = (name: string) =>
    !full &&
    update({ ...page, schedule: [...page.schedule, { name, date: "", venue: "", address: "", dress: "" }] });
  const setFunction = (index: number, change: Partial<Invite["schedule"][number]>) =>
    update({
      ...page,
      schedule: page.schedule.map((item, position) => (position === index ? { ...item, ...change } : item)),
    });
  return (
    <div className="space-y-4">
      {inviteTemplates[page.template].occasion === "Wedding" ? (
        <div className="space-y-2">
          <p className="text-ink-soft text-sm">Add a function in one tap:</p>
          <div className="flex flex-wrap gap-2" aria-label="Wedding schedule presets" role="group">
            {schedulePresets.map((name) => (
              <Button
                key={name}
                type="button"
                size="sm"
                variant="outline"
                disabled={full}
                onClick={() => addFunction(name)}
              >
                <Plus aria-hidden />
                {name}
              </Button>
            ))}
          </div>
        </div>
      ) : null}
      {page.schedule.length === 0 ? (
        <p className="border-line text-ink-muted rounded-xl border border-dashed px-4 py-6 text-center text-sm">
          No functions yet. Guests see the schedule in the order you add it.
        </p>
      ) : (
        <ol className="space-y-3">
          {page.schedule.map((event, index) => (
            <li key={index} className="border-line bg-paper rounded-xl border p-4">
              <div className="mb-3 flex items-center justify-between gap-2">
                <p className="text-ink text-sm font-semibold">
                  {event.name.trim() || `Function ${index + 1}`}
                </p>
                <Button
                  type="button"
                  size="icon-sm"
                  variant="ghost"
                  aria-label={`Remove function ${index + 1}`}
                  onClick={() =>
                    update({ ...page, schedule: page.schedule.filter((_, position) => position !== index) })
                  }
                >
                  <Trash2 aria-hidden />
                </Button>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                {(
                  [
                    ["name", "Function", 60],
                    ["venue", "Venue", 120],
                    ...(extended
                      ? ([
                          ["address", "Venue address", 180],
                          ["dress", "Dress code or colours", 80],
                        ] as const)
                      : []),
                  ] as const
                ).map(([key, label, limit]) => (
                  <Field key={key} label={label} htmlFor={`${panel}-f${index}-${key}`}>
                    <Input
                      id={`${panel}-f${index}-${key}`}
                      value={event[key]}
                      maxLength={limit}
                      onChange={(change) => setFunction(index, { [key]: change.target.value })}
                    />
                  </Field>
                ))}
                <EventDate
                  id={`${panel}-f${index}-date`}
                  value={event.date}
                  optional
                  onChange={(date) => setFunction(index, { date })}
                />
                <Field
                  label="Map link"
                  htmlFor={`${panel}-f${index}-map`}
                  hint="Optional. Shows a Directions link."
                  className="sm:col-span-2"
                >
                  <Input
                    id={`${panel}-f${index}-map`}
                    type="url"
                    maxLength={500}
                    value={event.mapUrl ?? ""}
                    onChange={(change) => setFunction(index, { mapUrl: change.target.value || undefined })}
                  />
                </Field>
              </div>
            </li>
          ))}
        </ol>
      )}
      <Button type="button" variant="outline" disabled={full} onClick={() => addFunction("")}>
        <Plus aria-hidden />
        Add function
      </Button>
    </div>
  );
}

type GalleryPage = { items: { ref: string; name: string; url: string }[]; has_more: boolean };
const isRef = (value: string) => value.startsWith("gallery:") || value.startsWith("upload:");

/**
 * Chooses photos: uploads and the booking's gallery for a studio, direct https links otherwise.
 * With limit 1 it picks a single photo (the cover), and a new choice replaces the old.
 */
export function PhotoPicker({
  uid,
  value,
  onChange,
  limit,
  bookingId,
  studio,
}: {
  uid: string;
  value: string[];
  onChange: (next: string[]) => void;
  limit: number;
  bookingId?: string | null;
  studio: boolean;
}) {
  const single = limit === 1;
  const noun = single ? "cover" : "photo";
  const [offset, setOffset] = useState(0);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const full = !single && value.length >= limit;
  const gallery = useQuery({
    queryKey: ["invitation-booking-photos", bookingId, offset],
    enabled: Boolean(studio && bookingId),
    queryFn: () => invitationApi(`/booking-photos/${bookingId}?offset=${offset}`) as Promise<GalleryPage>,
  });
  const add = (ref: string) => onChange(single ? [ref] : [...value, ref]);

  async function upload(file: File | undefined) {
    if (!file) return;
    setPending(true);
    setError("");
    try {
      const body = new FormData();
      body.set("file", file);
      const { ref } = await invitationApi("/photo-upload", "POST", body);
      add(ref);
    } catch {
      setError("The photo couldn't be uploaded. Choose a JPEG, PNG or WebP under 8 MB and try again.");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="space-y-4">
      {studio ? (
        <label
          className={cn(
            buttonVariants({ variant: "outline" }),
            "cursor-pointer has-[:disabled]:pointer-events-none has-[:disabled]:opacity-50",
          )}
        >
          <Upload aria-hidden />
          {single ? (value.length ? "Upload a different cover" : "Upload a cover") : "Upload photos"}
          <input
            type="file"
            className="sr-only"
            accept="image/jpeg,image/png,image/webp"
            disabled={pending || full}
            onChange={(event) => {
              void upload(event.target.files?.[0]);
              event.target.value = "";
            }}
          />
        </label>
      ) : null}

      {studio && bookingId ? (
        <div className="space-y-3">
          <p className="text-ink text-sm font-semibold">From this booking&apos;s gallery</p>
          {gallery.isPending ? (
            <div className="grid grid-cols-3 gap-2 sm:grid-cols-4" aria-hidden>
              {Array.from({ length: 8 }, (_, index) => (
                <div key={index} className="bg-surface-sunken shimmer aspect-[4/3] rounded-lg" />
              ))}
            </div>
          ) : gallery.isError ? (
            <ErrorState error={gallery.error} onRetry={() => void gallery.refetch()} />
          ) : gallery.data.items.length === 0 ? (
            <p className="border-line text-ink-muted rounded-xl border border-dashed px-4 py-6 text-center text-sm">
              No ready photos yet. Photos appear here once the booking&apos;s upload has finished processing.
            </p>
          ) : (
            <ul className="grid grid-cols-3 gap-2 sm:grid-cols-4">
              {gallery.data.items.map((photo) => {
                const on = value.includes(photo.ref);
                return (
                  <li key={photo.ref}>
                    <button
                      type="button"
                      aria-pressed={on}
                      aria-label={on ? `Remove ${photo.name}` : `Use ${photo.name} as ${noun}`}
                      disabled={!on && full}
                      onClick={() =>
                        on ? onChange(value.filter((ref) => ref !== photo.ref)) : add(photo.ref)
                      }
                      className={cn(
                        "focus-visible:ring-burgundy relative block w-full overflow-hidden rounded-lg border-2 outline-none focus-visible:ring-2 disabled:opacity-50",
                        on ? "border-peacock" : "border-transparent",
                      )}
                    >
                      <Image
                        src={photo.url}
                        alt=""
                        unoptimized
                        width={240}
                        height={180}
                        className="aspect-[4/3] w-full object-cover"
                      />
                      {on ? (
                        <span className="bg-peacock text-paper absolute top-1 right-1 flex size-5 items-center justify-center rounded-full">
                          <Check className="size-3" strokeWidth={3} aria-hidden />
                        </span>
                      ) : null}
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
          {offset > 0 || gallery.data?.has_more ? (
            <div className="flex justify-between gap-2">
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - 24))}
              >
                <ArrowLeft aria-hidden />
                Previous
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={!gallery.data?.has_more}
                onClick={() => setOffset(offset + 24)}
              >
                More photos
                <ArrowRight aria-hidden />
              </Button>
            </div>
          ) : null}
        </div>
      ) : null}

      {value.length ? (
        <ul className="space-y-2" aria-label={single ? "Chosen cover" : "Chosen photos"}>
          {value.map((photo, index) => {
            const label = single ? "Cover photo" : `Photo ${index + 1}`;
            return (
              <li key={index} className="flex items-end gap-2">
                {isRef(photo) ? (
                  <div className="flex flex-1 items-center gap-3">
                    <Image
                      src={invitationPhotoUrl(photo, undefined, bookingId)}
                      alt={label}
                      unoptimized
                      width={96}
                      height={64}
                      className="h-14 w-20 rounded-lg object-cover"
                    />
                    <span className="text-ink text-sm font-medium">{label}</span>
                  </div>
                ) : (
                  <Field label={`${label} link`} htmlFor={`${uid}-p${index}`} className="flex-1">
                    <Input
                      id={`${uid}-p${index}`}
                      type="url"
                      maxLength={500}
                      value={photo}
                      onChange={(event) =>
                        onChange(value.map((url, i) => (i === index ? event.target.value : url)))
                      }
                    />
                  </Field>
                )}
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  aria-label={`Remove ${label.toLowerCase()}`}
                  onClick={() => onChange(value.filter((_, i) => i !== index))}
                >
                  <Trash2 aria-hidden />
                </Button>
              </li>
            );
          })}
        </ul>
      ) : null}

      {!studio && !(single && value.length) ? (
        <Button type="button" variant="outline" disabled={full} onClick={() => onChange([...value, ""])}>
          <ImagePlus aria-hidden />
          {single ? "Add a cover by link" : "Add photo by link"}
        </Button>
      ) : null}
      {!single ? (
        <p className="text-ink-muted text-xs">
          {value.length} of {limit} in this section · up to {SITE_PHOTO_LIMIT} photos on the whole invitation.
        </p>
      ) : null}

      {pending ? (
        <p role="status" className="text-ink-soft text-sm">
          Uploading photo…
        </p>
      ) : null}
      {error ? (
        <p
          role="alert"
          className="border-danger/25 bg-danger-subtle text-danger rounded-lg border px-3 py-2 text-sm"
        >
          {error}
        </p>
      ) : null}
    </div>
  );
}
