"use client";

import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  ExternalLink,
  Eye,
  Maximize2,
  PencilLine,
  RefreshCw,
  Send,
  Sparkles,
} from "lucide-react";
import { useEffect, useId, useState, type CSSProperties } from "react";
import { z } from "zod";

import { CopyButton } from "@/components/shared/copy-button";
import { Field } from "@/components/shared/form-layout";
import { Stepper } from "@/components/shared/stepper";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { useBooking } from "@/features/studio-data";
import { cn } from "@/lib/utils";

import {
  INVITATION_PHOTO_LIMIT,
  emptyInvite,
  indiaTime,
  inviteSchema,
  inviteTemplates,
  isPhotoValue,
  occasions,
  readInvite,
  sampleWedding,
  signatures,
  withSections,
  type Invite,
} from "./invite-data";
import { EventDate, PageBuilder, PhotoPicker, ScheduleEditor, invitationApi } from "./invite-sections";
import { InvitationWebsite } from "./invite-site";
import { SignatureThumb, WeddingWebsite } from "./invite-website";
import styles from "./makers.module.css";

function palette(template: (typeof inviteTemplates)[number]) {
  return {
    "--card-paper": template.paper,
    "--card-ink": template.ink,
    "--card-accent": template.accent,
  } as CSSProperties;
}

const draftKey = "slate-website-invitation-draft-v1";
const draftSchema = inviteSchema.extend({
  phone: inviteSchema.shape.names,
  coverPhoto: z.string().max(500),
  photos: z.array(z.string().max(500)).max(12),
  mapUrl: z.string().max(500).optional(),
});
/** A draft can hold a half-typed photo link; drop those so the rest of the draft still restores. */
function readDraft(raw: string) {
  const value = JSON.parse(raw);
  for (const section of Array.isArray(value?.sections) ? value.sections : []) {
    if (section?.kind === "photos" && Array.isArray(section.photos))
      section.photos = section.photos.filter(
        (photo: unknown) => typeof photo === "string" && isPhotoValue(photo),
      );
  }
  const parsed = draftSchema.safeParse(value);
  return parsed.success ? { design: withSections(parsed.data), siteId: String(value.siteId ?? "") } : null;
}
/** Invitation cards are built from sections; the signature wedding websites have a fixed layout. */
const cardSteps = ["Design", "Details", "Page", "Share"] as const;
const websiteSteps = ["Design", "Details", "Couple", "Schedule", "Photos", "Share"] as const;
type Kind = "websites" | "cards";
const kindOf = (invite: Invite): Kind => (inviteTemplates[invite.template]?.signature ? "websites" : "cards");
function signatureHero(key: string) {
  return signatures.find((design) => design.key === key)?.hero ?? "";
}
const openingLabels = ["Rise into view", "Zoom in", "Fold open", "Slide in", "Reveal"];

type Site = { id: string; design: Invite };
type Reply = {
  name: string;
  attendance: string;
  party: number;
  note: string;
  events?: string[];
  dietary?: string;
};
type Notice = { tone: "info" | "danger" | "success"; text: string } | null;

const NOTICE_TONE = {
  info: "border-info/25 bg-info-subtle text-info",
  danger: "border-danger/25 bg-danger-subtle text-danger",
  success: "border-success/25 bg-success-subtle text-success",
} as const;

export function InviteMaker({ studioId, bookingId }: { studioId?: string; bookingId?: string }) {
  return studioId && bookingId ? (
    <BookingInviteMaker key={bookingId} studioId={studioId} bookingId={bookingId} />
  ) : (
    <InviteEditor studioId={studioId} initial={emptyInvite} />
  );
}

/** Starts an invitation from a booking: names, the main ceremony and every function, with map links. */
function BookingInviteMaker({ bookingId, studioId }: { bookingId: string; studioId: string }) {
  const booking = useBooking(bookingId);
  if (booking.isPending) return <RowsSkeleton rows={4} />;
  if (booking.error || !booking.data) {
    return <ErrorState error={booking.error} onRetry={() => void booking.refetch()} />;
  }
  const order = booking.data;
  const functions = [...order.functions].sort(
    (a, b) =>
      (a.event_date ?? "9999").localeCompare(b.event_date ?? "9999") ||
      (a.start_time ?? "99:99").localeCompare(b.start_time ?? "99:99"),
  );
  const when = (event: (typeof functions)[number]) =>
    event.event_date ? event.event_date + (event.start_time ? "T" + event.start_time.slice(0, 5) : "") : "";
  const https = (url?: string | null) => (url?.startsWith("https://") ? url.slice(0, 500) : undefined);
  const dated = functions.filter((event) => event.event_date && !event.date_tentative);
  const ceremony = dated.find((event) => /wedding|muhurtham|ceremony|phera/i.test(event.name)) ?? dated[0];
  const initial: Invite = {
    ...emptyInvite,
    bookingId,
    names: ([order.bride_name, order.groom_name].filter(Boolean).join(" & ") || order.title).slice(0, 100),
    venue: ceremony?.venue?.slice(0, 120) ?? "",
    mapUrl: https(ceremony?.map_url),
    date: ceremony ? when(ceremony) : "",
    schedule: functions.slice(0, 8).map((event) => ({
      name: event.name.slice(0, 60),
      date: event.date_tentative ? "" : when(event),
      venue: event.venue?.slice(0, 120) ?? "",
      address: "",
      dress: "",
      mapUrl: https(event.map_url),
    })),
  };
  return (
    <div className="space-y-4">
      <div className="border-line bg-hero shadow-card flex flex-wrap items-center justify-between gap-3 rounded-2xl border px-5 py-4">
        <div className="min-w-0">
          <p className="text-ink text-sm font-semibold">Started from {order.title}</p>
          <p className="text-ink-soft text-sm">
            Names, dates, venues and map links come from the booking. Review them, then pick photos from its
            gallery.
            {functions.length > 8 ? " Only the first eight functions were copied." : ""}
          </p>
        </div>
        <Link href={`/bookings/${bookingId}`} className={buttonVariants({ variant: "outline", size: "sm" })}>
          <ArrowLeft aria-hidden />
          Back to booking
        </Link>
      </div>
      <InviteEditor studioId={studioId} initial={initial} />
    </div>
  );
}

function InviteEditor({ studioId, initial }: { studioId?: string; initial: Invite }) {
  const uid = useId();
  const storageKey =
    draftKey + (studioId ? ":" + studioId : "") + (initial.bookingId ? ":" + initial.bookingId : "");
  const [siteId, setSiteId] = useState("");
  const [sites, setSites] = useState<Site[]>([]);
  const [replies, setReplies] = useState<Reply[] | null>(null);
  const [loadingReplies, setLoadingReplies] = useState(false);
  const [publishing, setPublishing] = useState<"idle" | "pending" | "success">("idle");
  const [data, setData] = useState<Invite>(() => withSections(initial));
  const [fullPreview, setFullPreview] = useState(false);
  const [step, setStep] = useState(0);
  const [restored, setRestored] = useState(false);
  const [occasion, setOccasion] = useState("Wedding");
  const [tone, setTone] = useState("All");
  const [kind, setKind] = useState<Kind>(() => kindOf(initial));
  const [share, setShare] = useState("");
  const [notice, setNotice] = useState<Notice>(null);
  // Phones and tablets show one pane at a time; desktop shows both side by side.
  const [pane, setPane] = useState<"edit" | "preview">("edit");
  const signature = inviteTemplates[data.template]?.signature;
  const steps: readonly string[] = signature ? websiteSteps : cardSteps;

  useEffect(() => {
    function restoreDraft() {
      try {
        const raw = localStorage.getItem(storageKey);
        const saved = raw ? readDraft(raw) : null;
        if (!saved) return;
        setData(saved.design);
        setOccasion(inviteTemplates[saved.design.template].occasion);
        setKind(kindOf(saved.design));
        setRestored(true);
        setSiteId(saved.siteId);
      } catch {
        // An unavailable browser store still allows editing and sharing.
      }
    }
    restoreDraft();
  }, [storageKey]);

  useEffect(() => {
    if (!studioId) return;
    let active = true;
    invitationApi("")
      .then((result) => {
        // A booking shows only its own invitations; the plain maker shows the ones not tied to a booking.
        if (active)
          setSites(
            (result as Site[]).filter(
              (site) => (site.design.bookingId ?? null) === (initial.bookingId ?? null),
            ),
          );
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [studioId, initial.bookingId]);

  function save(next: Invite, id = siteId) {
    try {
      localStorage.setItem(storageKey, JSON.stringify({ ...next, siteId: id }));
    } catch {
      // Keep the current editor usable if browser storage is unavailable.
    }
  }
  function update(next: Invite) {
    setData(next);
    save(next);
    setShare("");
    setNotice(null);
    setPublishing("idle");
  }
  function goTo(index: number) {
    setStep(index);
    setNotice(null);
  }

  async function publish() {
    // A wedding website has no sections; sending them would let an RSVP-less card setting close its replies.
    const parsed = inviteSchema.safeParse(signature ? { ...data, sections: undefined } : data);
    const issues = parsed.success ? [] : parsed.error.issues;
    const fail = (index: number, text: string) => {
      setStep(index);
      setNotice({ tone: "danger", text });
    };
    if (issues.some((issue) => issue.path[0] === "coverPhoto"))
      return fail(1, "The cover needs a direct image link that starts with https://.");
    if (issues.some((issue) => issue.path[0] === "mapUrl"))
      return fail(1, "Map links must start with https://. Fix the link or leave it empty.");
    if (issues.some((issue) => issue.path[0] === "sections" || issue.path[0] === "schedule"))
      return fail(
        Math.max(steps.indexOf("Page" as never), steps.indexOf("Schedule" as never)),
        "Check the page: photo links and map links must start with https://, and headings stay under 80 characters.",
      );
    const phoneOk = /^\+?[1-9]\d{7,14}$/.test(data.phone.replaceAll(" ", ""));
    if (!parsed.success || !data.names.trim() || !indiaTime(data.date) || (data.phone && !phoneOk))
      return fail(
        1,
        "Add the names or event title and the date. A WhatsApp number needs its country code, like +91 98765 43210.",
      );
    if (!studioId && !data.phone && data.sections?.some((section) => section.kind === "rsvp"))
      return fail(
        1,
        "The RSVP form sends replies to your WhatsApp. Add your number, or remove the RSVP section from the page.",
      );
    const url = new URL("/celebration", window.location.origin);
    if (studioId) {
      setPublishing("pending");
      try {
        const saved = await invitationApi(siteId ? "/" + siteId : "", siteId ? "PUT" : "POST", {
          design: parsed.data,
        });
        setSiteId(saved.id);
        setSites((previous) => [
          ...previous.filter((site) => site.id !== saved.id),
          { id: saved.id, design: parsed.data },
        ]);
        save(parsed.data, saved.id);
        url.searchParams.set("site", saved.id);
      } catch {
        setPublishing("idle");
        setNotice({
          tone: "danger",
          text: "The invitation couldn't be published. Check your connection and try again.",
        });
        return;
      }
    } else {
      url.hash = encodeURIComponent(JSON.stringify(parsed.data));
    }
    setPublishing("success");
    setShare(url.href);
    setNotice({
      tone: "success",
      text: studioId
        ? "Published. Guests who already have the link see the update."
        : "Your invitation link is ready.",
    });
  }

  const current = steps[step];
  const shown = inviteTemplates.filter((template) =>
    kind === "websites"
      ? template.signature
      : !template.signature &&
        (occasion === "All occasions" || template.occasion === occasion) &&
        (tone === "All" || template.tone === tone),
  );
  const contacts = [0, 1].map((index) => data.contacts[index] ?? { name: "", phone: "" });
  function setContact(index: number, change: Partial<Invite["contacts"][number]>) {
    const next = contacts.map((contact, i) => (i === index ? { ...contact, ...change } : contact));
    update({ ...data, contacts: next.filter((contact) => contact.name || contact.phone) });
  }
  const coming = replies?.filter((r) => r.attendance === "Coming").reduce((sum, r) => sum + r.party, 0) ?? 0;

  return (
    <div className="space-y-4">
      {/* Phones and tablets: an in-page switch (not floating) between the editor and the live preview. */}
      <div
        role="group"
        aria-label="Builder navigation"
        className="border-line bg-surface-sunken grid grid-cols-2 gap-1 rounded-xl border p-1 lg:hidden"
      >
        <button
          type="button"
          aria-pressed={pane === "edit"}
          onClick={() => setPane("edit")}
          className={cn(
            "flex min-h-11 items-center justify-center gap-2 rounded-lg text-sm font-semibold transition-colors",
            pane === "edit"
              ? "bg-primary text-primary-foreground shadow-cta"
              : "text-ink-soft hover:bg-surface",
          )}
        >
          <PencilLine className="size-4" aria-hidden />
          Edit
        </button>
        <button
          type="button"
          aria-pressed={pane === "preview"}
          onClick={() => setPane("preview")}
          className={cn(
            "flex min-h-11 items-center justify-center gap-2 rounded-lg text-sm font-semibold transition-colors",
            pane === "preview" ? "bg-peacock text-paper shadow-card" : "text-ink-soft hover:bg-surface",
          )}
        >
          <Eye className="size-4" aria-hidden />
          Preview
        </button>
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(19rem,24rem)] xl:gap-8">
        <form
          id="website-invitation-preview-editor"
          noValidate
          className={cn("min-w-0 space-y-4", pane !== "edit" && "max-lg:hidden")}
          onSubmit={(event) => {
            event.preventDefault();
            void publish();
          }}
        >
          <Stepper label="Invitation sections" steps={steps} current={step} onSelect={goTo} />

          {(studioId && sites.length > 0) || restored ? (
            <div className="flex flex-wrap items-end justify-between gap-3">
              {studioId && sites.length > 0 ? (
                <Field label="Published invitation" htmlFor={`${uid}-site`} className="w-full sm:w-72">
                  <NativeSelect
                    id={`${uid}-site`}
                    value={siteId}
                    onChange={(event) => {
                      const selected = sites.find((site) => site.id === event.target.value);
                      const design = selected?.design ?? initial;
                      setSiteId(selected?.id ?? "");
                      setReplies(null);
                      setNotice(null);
                      setShare("");
                      setPublishing("idle");
                      setData(withSections(design));
                      setOccasion(selected ? inviteTemplates[design.template].occasion : "Wedding");
                      setKind(kindOf(design));
                      save(design, selected?.id ?? "");
                    }}
                  >
                    <option value="">New invitation</option>
                    {sites.map((site) => (
                      <option key={site.id} value={site.id}>
                        {site.design.names}
                      </option>
                    ))}
                  </NativeSelect>
                </Field>
              ) : null}
              {restored ? <Badge variant="neutral">Draft restored from this browser</Badge> : null}
            </div>
          ) : null}

          <section
            aria-labelledby={`${uid}-heading`}
            className="bg-surface border-line shadow-card space-y-5 rounded-2xl border p-5 sm:p-6"
          >
            <div>
              <p className="text-champagne-deep text-caption font-semibold">
                Step {step + 1} of {steps.length}
              </p>
              <h2 id={`${uid}-heading`} className="text-section font-bold">
                {
                  {
                    Design: "Choose a design",
                    Details: "Invitation details",
                    Couple: "Bride, groom and story",
                    Schedule: "Schedule",
                    Photos: "Photos",
                    Page: "Build the page",
                    Share: "Publish and share",
                  }[current]
                }
              </h2>
            </div>

            {current === "Design" ? (
              <div className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-3">
                  <Field label="Design type" htmlFor={`${uid}-kind`}>
                    <NativeSelect
                      id={`${uid}-kind`}
                      value={kind}
                      onChange={(event) => setKind(event.target.value as Kind)}
                    >
                      <option value="websites">Wedding websites</option>
                      <option value="cards">Invitation cards</option>
                    </NativeSelect>
                  </Field>
                  {kind === "cards" ? (
                    <>
                      <Field label="Occasion" htmlFor={`${uid}-occasion`}>
                        <NativeSelect
                          id={`${uid}-occasion`}
                          value={occasion}
                          onChange={(event) => setOccasion(event.target.value)}
                        >
                          <option>All occasions</option>
                          {occasions.map((name) => (
                            <option key={name}>{name}</option>
                          ))}
                        </NativeSelect>
                      </Field>
                      <Field label="Colour" htmlFor={`${uid}-tone`}>
                        <NativeSelect
                          id={`${uid}-tone`}
                          value={tone}
                          onChange={(event) => setTone(event.target.value)}
                        >
                          <option value="All">Light and dark</option>
                          <option>Light</option>
                          <option>Dark</option>
                        </NativeSelect>
                      </Field>
                    </>
                  ) : null}
                </div>
                <p className="text-ink-muted text-sm">
                  {kind === "websites"
                    ? "Full one-page wedding websites with the couple, your story, every function, directions and RSVP."
                    : `${shown.length} ${shown.length === 1 ? "design" : "designs"}, each built from sections you arrange.`}{" "}
                  Your choice shows in the preview.
                </p>
                {kind === "websites" && !data.names.trim() ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      update({
                        ...sampleWedding,
                        template: signature ? data.template : sampleWedding.template,
                        bookingId: data.bookingId,
                        phone: data.phone,
                        coverPhoto: data.coverPhoto,
                        photos: data.photos,
                        sections: data.sections,
                      })
                    }
                  >
                    <Sparkles aria-hidden />
                    Fill with a sample couple
                  </Button>
                ) : null}
                <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 2xl:grid-cols-4">
                  {shown.map((template) => {
                    const picked = template.id === data.template;
                    return (
                      <li key={template.id} className="min-w-0">
                        <button
                          type="button"
                          aria-pressed={picked}
                          onClick={() => {
                            const next = { ...data, template: template.id };
                            update(template.signature ? next : withSections(next));
                          }}
                          className={cn(
                            "group/design bg-surface focus-visible:ring-ring/50 relative flex w-full min-w-0 flex-col overflow-hidden rounded-xl border text-left transition-[border-color,box-shadow] outline-none focus-visible:ring-3",
                            picked
                              ? "border-rani ring-rani/25 shadow-card ring-3"
                              : "border-line hover:border-burgundy/50 hover:shadow-card",
                          )}
                        >
                          {/* The design's own palette: studio-chosen content, like client-gallery themes. */}
                          {template.signature ? (
                            <SignatureThumb design={template.signature} names={data.names.trim()} />
                          ) : (
                            <span
                              className="block bg-(--card-paper) p-3 text-(--card-ink)"
                              style={palette(template)}
                              aria-hidden="true"
                            >
                              <span
                                className={cn(styles.templateArt, "aspect-[4/3]")}
                                data-opening={template.opening}
                              >
                                <span className="line-clamp-2 text-center">
                                  {data.names.trim() || template.occasion}
                                </span>
                              </span>
                            </span>
                          )}
                          <span className="block min-w-0 px-3 py-2">
                            <span className="text-ink line-clamp-2 block text-sm leading-snug font-semibold">
                              {template.name}
                            </span>
                            <span className="text-ink-muted block truncate text-xs">
                              {template.signature
                                ? signatureHero(template.signature)
                                : openingLabels[template.opening]}
                            </span>
                          </span>
                          {picked ? (
                            <span className="bg-primary text-primary-foreground shadow-cta absolute top-2 right-2 flex size-6 items-center justify-center rounded-full">
                              <Check className="size-3.5" strokeWidth={3} aria-hidden />
                              <span className="sr-only">Selected</span>
                            </span>
                          ) : null}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ) : null}

            {current === "Details" ? (
              <div className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field
                    label="Names or event title"
                    htmlFor={`${uid}-names`}
                    required
                    className="sm:col-span-2"
                  >
                    <Input
                      id={`${uid}-names`}
                      maxLength={100}
                      value={data.names}
                      onChange={(event) => update({ ...data, names: event.target.value })}
                    />
                  </Field>
                  <EventDate
                    id={`${uid}-date`}
                    value={data.date}
                    onChange={(date) => update({ ...data, date })}
                  />
                  <Field
                    label="WhatsApp number"
                    htmlFor={`${uid}-phone`}
                    hint={
                      studioId
                        ? "Optional. Guests can message the family from the invitation. With country code, like +91 98765 43210."
                        : "Replies from the RSVP form arrive here. With country code, like +91 98765 43210."
                    }
                  >
                    <Input
                      id={`${uid}-phone`}
                      type="tel"
                      maxLength={20}
                      value={data.phone}
                      onChange={(event) => update({ ...data, phone: event.target.value })}
                    />
                  </Field>
                  <Field label="Venue" htmlFor={`${uid}-venue`}>
                    <Input
                      id={`${uid}-venue`}
                      maxLength={120}
                      value={data.venue}
                      onChange={(event) => update({ ...data, venue: event.target.value })}
                    />
                  </Field>
                  <Field label="Venue address" htmlFor={`${uid}-address`}>
                    <Input
                      id={`${uid}-address`}
                      maxLength={180}
                      value={data.address}
                      onChange={(event) => update({ ...data, address: event.target.value })}
                    />
                  </Field>
                  <Field
                    label="Map link"
                    htmlFor={`${uid}-map`}
                    hint="Optional. Without it, guests get a Maps search for the venue."
                    className="sm:col-span-2"
                  >
                    <Input
                      id={`${uid}-map`}
                      type="url"
                      maxLength={500}
                      value={data.mapUrl ?? ""}
                      onChange={(event) => update({ ...data, mapUrl: event.target.value || undefined })}
                    />
                  </Field>
                </div>
                {signature ? (
                  <Field label="Message to guests" htmlFor={`${uid}-note`} hint={`${data.note.length}/400`}>
                    <Textarea
                      id={`${uid}-note`}
                      maxLength={400}
                      rows={3}
                      value={data.note}
                      onChange={(event) => update({ ...data, note: event.target.value })}
                    />
                  </Field>
                ) : null}
                {signature ? (
                  <>
                    <div className="grid gap-4 sm:grid-cols-2">
                      <Field
                        label="Family line"
                        htmlFor={`${uid}-family`}
                        hint="Shown at the foot of the page."
                      >
                        <Input
                          id={`${uid}-family`}
                          maxLength={140}
                          placeholder="With love from the Sharma & Mehta families"
                          value={data.family}
                          onChange={(event) => update({ ...data, family: event.target.value })}
                        />
                      </Field>
                      <Field label="Wedding hashtag" htmlFor={`${uid}-hashtag`}>
                        <Input
                          id={`${uid}-hashtag`}
                          maxLength={40}
                          placeholder="#AnArjunStory"
                          value={data.hashtag}
                          onChange={(event) => update({ ...data, hashtag: event.target.value })}
                        />
                      </Field>
                      {contacts.map((contact, index) => (
                        <div key={index} className="contents">
                          <Field label={`Family contact ${index + 1} name`} htmlFor={`${uid}-c${index}-name`}>
                            <Input
                              id={`${uid}-c${index}-name`}
                              maxLength={60}
                              value={contact.name}
                              onChange={(event) => setContact(index, { name: event.target.value })}
                            />
                          </Field>
                          <Field
                            label={`Family contact ${index + 1} phone`}
                            htmlFor={`${uid}-c${index}-phone`}
                          >
                            <Input
                              id={`${uid}-c${index}-phone`}
                              type="tel"
                              maxLength={20}
                              value={contact.phone}
                              onChange={(event) =>
                                setContact(index, { phone: event.target.value.replace(/[^\d+ ]/g, "") })
                              }
                            />
                          </Field>
                        </div>
                      ))}
                    </div>
                    <Field
                      label="Travel and stay"
                      htmlFor={`${uid}-travel`}
                      hint="Nearest airport, hotel block, local tips. One per line."
                    >
                      <Textarea
                        id={`${uid}-travel`}
                        maxLength={800}
                        rows={3}
                        value={data.travel}
                        onChange={(event) => update({ ...data, travel: event.target.value })}
                      />
                    </Field>
                  </>
                ) : null}
                <section aria-labelledby={`${uid}-cover`} className="border-line space-y-3 border-t pt-4">
                  <div>
                    <h3 id={`${uid}-cover`} className="text-subsection font-semibold">
                      Cover photo
                    </h3>
                    <p className="text-ink-soft text-sm">
                      Fills the first screen behind the names. Optional: without one, the design&apos;s
                      colours show.
                    </p>
                  </div>
                  <PhotoPicker
                    uid={`${uid}-cover`}
                    value={data.coverPhoto ? [data.coverPhoto] : []}
                    onChange={(next) => update({ ...data, coverPhoto: next[0] ?? "" })}
                    limit={1}
                    bookingId={data.bookingId}
                    studio={Boolean(studioId)}
                  />
                </section>
              </div>
            ) : null}

            {current === "Page" ? (
              <PageBuilder
                uid={uid}
                data={data}
                update={update}
                studio={Boolean(studioId)}
                onEditDetails={() => goTo(1)}
              />
            ) : null}

            {current === "Couple" ? (
              <div className="space-y-5">
                {!signature ? (
                  <p className="border-line text-ink-muted rounded-xl border border-dashed px-4 py-4 text-sm">
                    Invitation cards don&apos;t show these. Pick a wedding website design to use them.
                  </p>
                ) : null}
                {(["bride", "groom"] as const).map((role) => (
                  <fieldset key={role} className="grid gap-4 sm:grid-cols-2">
                    <legend className="text-subsection mb-2 font-semibold">
                      {role === "bride" ? "Bride" : "Groom"}
                    </legend>
                    <Field
                      label={`${role === "bride" ? "Bride" : "Groom"}'s full name`}
                      htmlFor={`${uid}-${role}-name`}
                    >
                      <Input
                        id={`${uid}-${role}-name`}
                        maxLength={60}
                        value={data[role].name}
                        onChange={(event) =>
                          update({ ...data, [role]: { ...data[role], name: event.target.value } })
                        }
                      />
                    </Field>
                    <Field
                      label="Parents"
                      htmlFor={`${uid}-${role}-parents`}
                      hint={role === "bride" ? 'Shown as "Daughter of …"' : 'Shown as "Son of …"'}
                    >
                      <Input
                        id={`${uid}-${role}-parents`}
                        maxLength={140}
                        value={data[role].parents}
                        onChange={(event) =>
                          update({ ...data, [role]: { ...data[role], parents: event.target.value } })
                        }
                      />
                    </Field>
                    <Field
                      label="A line about them"
                      htmlFor={`${uid}-${role}-intro`}
                      className="sm:col-span-2"
                      hint={`${data[role].intro.length}/240`}
                    >
                      <Textarea
                        id={`${uid}-${role}-intro`}
                        maxLength={240}
                        rows={2}
                        value={data[role].intro}
                        onChange={(event) =>
                          update({ ...data, [role]: { ...data[role], intro: event.target.value } })
                        }
                      />
                    </Field>
                  </fieldset>
                ))}
                <Field
                  label="How we met"
                  htmlFor={`${uid}-story`}
                  hint={`Leave a blank line between paragraphs (the cinematic design shows each as a chapter). ${data.story.length}/1500`}
                >
                  <Textarea
                    id={`${uid}-story`}
                    maxLength={1500}
                    rows={6}
                    value={data.story}
                    onChange={(event) => update({ ...data, story: event.target.value })}
                  />
                </Field>
              </div>
            ) : null}

            {current === "Schedule" ? (
              <ScheduleEditor panel={`${uid}-schedule`} page={data} update={update} extended />
            ) : null}

            {current === "Photos" ? (
              <div className="space-y-3">
                <p className="text-ink-soft text-sm">
                  Shown in the gallery and beside your story. The cover is set in Details.
                </p>
                <PhotoPicker
                  uid={`${uid}-photos`}
                  value={data.photos}
                  onChange={(photos) => update({ ...data, photos })}
                  limit={INVITATION_PHOTO_LIMIT}
                  bookingId={data.bookingId}
                  studio={Boolean(studioId)}
                />
              </div>
            ) : null}

            {current === "Share" ? (
              <div className="space-y-4">
                <p className="text-ink-soft text-sm">
                  {studioId
                    ? "Publishing again keeps the same guest link, so you can fix details after sharing."
                    : "Anyone with the link can see its details. After editing, share the new link with your guests."}
                </p>
                {share ? (
                  <div className="bg-peacock-subtle/60 border-peacock/20 space-y-3 rounded-xl border p-4">
                    <Field label="Invitation link" htmlFor={`${uid}-link`}>
                      <Input
                        id={`${uid}-link`}
                        readOnly
                        value={share}
                        onFocus={(event) => event.target.select()}
                      />
                    </Field>
                    <div className="flex flex-wrap gap-2">
                      <CopyButton text={share} variant="outline">
                        Copy link
                      </CopyButton>
                      <a
                        href={share}
                        target="_blank"
                        rel="noreferrer"
                        className={buttonVariants({ variant: "outline" })}
                      >
                        <ExternalLink aria-hidden />
                        Open invitation
                      </a>
                    </div>
                  </div>
                ) : null}
                {siteId ? (
                  <div className="border-line space-y-3 border-t pt-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-subsection font-semibold">Guest replies</h3>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        state={loadingReplies ? "pending" : "idle"}
                        disabled={loadingReplies}
                        onClick={async () => {
                          setLoadingReplies(true);
                          try {
                            setReplies(await invitationApi("/" + siteId + "/replies"));
                          } catch {
                            setNotice({
                              tone: "danger",
                              text: "Guest replies couldn't be loaded. Try again.",
                            });
                          } finally {
                            setLoadingReplies(false);
                          }
                        }}
                      >
                        <RefreshCw aria-hidden />
                        {replies ? "Refresh replies" : "View replies"}
                      </Button>
                    </div>
                    {replies ? (
                      replies.length === 0 ? (
                        <p className="text-ink-muted text-sm">
                          No replies yet. They appear here as guests RSVP.
                        </p>
                      ) : (
                        <>
                          <div className="flex flex-wrap gap-2">
                            <Badge variant="success">{coming} people coming</Badge>
                            {(["Coming", "Maybe", "Can't come"] as const).map((value) => (
                              <Badge key={value} variant="neutral">
                                {value}: {replies.filter((r) => r.attendance === value).length}
                              </Badge>
                            ))}
                          </div>
                          <ul className="divide-line border-line divide-y rounded-xl border">
                            {replies.map((r, index) => (
                              <li key={index} className="px-4 py-3 text-sm">
                                <p className="text-ink font-medium">
                                  {r.name}{" "}
                                  <span className="text-ink-soft font-normal">
                                    · {r.attendance}
                                    {r.attendance === "Can't come" ? "" : ` · ${r.party}`}
                                  </span>
                                </p>
                                {r.events?.length || r.dietary ? (
                                  <p className="text-ink-soft mt-0.5">
                                    {[r.events?.join(", "), r.dietary].filter(Boolean).join(" · ")}
                                  </p>
                                ) : null}
                                {r.note ? <p className="text-ink-soft mt-0.5">{r.note}</p> : null}
                              </li>
                            ))}
                          </ul>
                        </>
                      )
                    ) : null}
                  </div>
                ) : null}
              </div>
            ) : null}

            {notice ? (
              <p
                role="status"
                className={cn("rounded-lg border px-3 py-2 text-sm", NOTICE_TONE[notice.tone])}
              >
                {notice.text}
              </p>
            ) : (
              <p role="status" className="sr-only" />
            )}

            <div className="border-line flex flex-wrap items-center justify-between gap-2 border-t pt-4">
              {step > 0 ? (
                <Button type="button" variant="ghost" onClick={() => goTo(step - 1)}>
                  <ArrowLeft aria-hidden />
                  Back
                </Button>
              ) : (
                <span />
              )}
              {current === "Share" ? (
                <Button type="submit" state={publishing} disabled={publishing === "pending"}>
                  <Send aria-hidden />
                  {studioId ? (siteId ? "Publish updates" : "Publish invitation") : "Create invitation link"}
                </Button>
              ) : (
                <Button type="button" onClick={() => goTo(step + 1)}>
                  Continue to {steps[step + 1].toLowerCase()}
                  <ArrowRight aria-hidden />
                </Button>
              )}
            </div>
          </section>
        </form>

        <aside
          id="website-invitation-preview"
          aria-label="Invitation preview"
          className={cn("min-w-0 space-y-2 lg:sticky lg:top-6", pane !== "preview" && "max-lg:hidden")}
        >
          <div className="flex items-center justify-between gap-2">
            <p className="text-ink-muted flex items-center gap-1.5 text-xs font-medium">
              <Eye className="text-peacock size-3.5" aria-hidden />
              Live preview on a phone
            </p>
            <Button type="button" size="sm" variant="ghost" onClick={() => setFullPreview(true)}>
              <Maximize2 aria-hidden />
              Full screen
            </Button>
          </div>
          {/* Scrolls like the guest's phone screen; the cover fills one frame. */}
          <div
            tabIndex={0}
            aria-label="Invitation preview, scrollable"
            className="border-line shadow-card focus-visible:ring-burgundy h-[min(72svh,46rem)] overflow-y-auto overscroll-contain rounded-2xl border outline-none focus-visible:ring-2"
          >
            {signature ? (
              <WeddingWebsite data={data} design={signature} sample />
            ) : (
              <InvitationWebsite
                key={data.template}
                data={data}
                sample
                replyTo={studioId ? "site" : "whatsapp"}
                screen="min(72svh, 46rem)"
              />
            )}
          </div>
          <Dialog open={fullPreview} onOpenChange={setFullPreview}>
            <DialogContent className="grid h-[90svh] w-[min(72rem,calc(100%-2rem))] max-w-none grid-rows-[auto_minmax(0,1fr)] gap-0 overflow-hidden p-0 sm:max-w-none">
              {/* A light bar keeps the close button visible over dark designs. */}
              <div className="border-line bg-surface border-b py-2 pr-12 pl-4">
                <DialogTitle>Full-screen preview</DialogTitle>
                <DialogDescription className="text-caption">
                  As guests see it on a computer. Forms send nothing here.
                </DialogDescription>
              </div>
              <div className="h-full overflow-y-auto overscroll-contain">
                {signature ? (
                  <WeddingWebsite data={data} design={signature} sample />
                ) : (
                  <InvitationWebsite
                    data={data}
                    sample
                    replyTo={studioId ? "site" : "whatsapp"}
                    screen="90svh"
                  />
                )}
              </div>
            </DialogContent>
          </Dialog>
        </aside>
      </div>
    </div>
  );
}

export function SharedInvitation() {
  const [data, setData] = useState<Invite | null | undefined>(undefined);
  const [siteId, setSiteId] = useState<string>();
  useEffect(() => {
    let active = true;
    function read() {
      const id = new URLSearchParams(window.location.search).get("site");
      if (!id) {
        setData(readInvite(window.location.hash));
        return;
      }
      setSiteId(id);
      invitationApi("/" + encodeURIComponent(id) + "/public")
        .then((result) => {
          const parsed = inviteSchema.safeParse(result);
          if (active) setData(parsed.success ? parsed.data : null);
        })
        .catch(() => {
          if (active) setData(null);
        });
    }
    read();
    window.addEventListener("hashchange", read);
    return () => {
      active = false;
      window.removeEventListener("hashchange", read);
    };
  }, []);
  return (
    <main>
      {data === undefined ? (
        <p className={styles.guestState}>Opening invitation…</p>
      ) : data && inviteTemplates[data.template]?.signature ? (
        <WeddingWebsite data={data} design={inviteTemplates[data.template].signature!} siteId={siteId} />
      ) : data ? (
        <InvitationWebsite
          key={JSON.stringify(data)}
          data={data}
          siteId={siteId}
          replyTo={siteId ? "site" : "whatsapp"}
        />
      ) : (
        <h1 className={styles.guestState}>This invitation link is incomplete or invalid.</h1>
      )}
    </main>
  );
}
