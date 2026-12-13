"use client";

import { useQuery } from "@tanstack/react-query";
import Image from "next/image";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  ExternalLink,
  Eye,
  ImagePlus,
  PencilLine,
  Plus,
  RefreshCw,
  Send,
  Trash2,
  Upload,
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
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { useBooking } from "@/features/studio-data";
import { cn } from "@/lib/utils";

import {
  emptyInvite,
  INVITATION_PHOTO_LIMIT,
  indiaTime,
  invitationPhotoUrl,
  inviteDate,
  inviteSchema,
  inviteTemplates,
  occasions,
  readInvite,
  type Invite,
} from "./invite-data";
import styles from "./makers.module.css";

function palette(template: (typeof inviteTemplates)[number]) {
  return {
    "--card-paper": template.paper,
    "--card-ink": template.ink,
    "--card-accent": template.accent,
  } as CSSProperties;
}

async function invitationApi(path: string, method = "GET", body?: object | FormData) {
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

export function Invitation({
  data,
  sample = false,
  siteId,
}: {
  data: Invite;
  sample?: boolean;
  siteId?: string;
}) {
  const [replyStatus, setReplyStatus] = useState("");
  const [replyPending, setReplyPending] = useState(false);
  const [opened, setOpened] = useState(false);
  const [now, setNow] = useState(0);
  const [reply, setReply] = useState("Coming");
  const template = inviteTemplates[data.template];
  const date = indiaTime(data.date);
  const phone = data.phone.replace(/\D/g, "");
  const location = [data.venue, data.address].filter(Boolean).join(", ");
  const coverUrl = invitationPhotoUrl(data.coverPhoto, siteId, data.bookingId);
  const photoUrls = data.photos
    .map((photo) => invitationPhotoUrl(photo, siteId, data.bookingId))
    .filter(Boolean);
  const maps = data.mapUrl?.startsWith("https://")
    ? data.mapUrl
    : location
      ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(location)}`
      : "";

  useEffect(() => {
    if (!opened) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [opened]);

  const remaining = now && date ? Math.max(0, Math.floor((date.getTime() - now) / 1000)) : 0;
  const days = Math.floor(remaining / 86400);
  const hours = Math.floor(remaining / 3600) % 24;
  const minutes = Math.floor(remaining / 60) % 60;
  const seconds = remaining % 60;

  return (
    <article className={styles.invitation} data-opening={template.opening} style={palette(template)}>
      {!opened ? (
        <button
          className={styles.cover}
          type="button"
          onClick={() => {
            setNow(Date.now());
            setOpened(true);
          }}
        >
          <span>{template.occasion}</span>
          <strong>{data.names || "Your celebration"}</strong>
          <span>Open invitation</span>
        </button>
      ) : (
        <div className={styles.inviteBody}>
          <header>
            <p>{template.occasion}</p>
            <h2>{data.names || "Your celebration"}</h2>
            <p>{inviteDate(data.date)}</p>
          </header>
          {coverUrl && (
            <Image
              className={styles.invitePhoto}
              src={coverUrl}
              alt="Invitation cover photo"
              unoptimized
              width={720}
              height={480}
            />
          )}
          {data.note && <p className={styles.terms}>{data.note}</p>}
          {remaining > 0 && (
            <div className={styles.countdown} aria-label="Countdown">
              {[
                [days, "Days"],
                [hours, "Hours"],
                [minutes, "Minutes"],
                [seconds, "Seconds"],
              ].map(([value, label]) => (
                <span key={label}>
                  <strong>{String(value).padStart(2, "0")}</strong>
                  {label}
                </span>
              ))}
            </div>
          )}
          {data.schedule.some((event) => event.name) && (
            <section>
              <h3>Schedule</h3>
              <ol>
                {data.schedule
                  .filter((event) => event.name)
                  .map((event, index) => (
                    <li key={index}>
                      <strong>{event.name}</strong>
                      <p>{[inviteDate(event.date), event.venue].filter(Boolean).join(" · ")}</p>
                      {event.mapUrl?.startsWith("https://") && (
                        <a href={event.mapUrl} target="_blank" rel="noreferrer">
                          Directions
                        </a>
                      )}
                    </li>
                  ))}
              </ol>
            </section>
          )}
          {photoUrls.length > 0 && (
            <section>
              <h3>Photos</h3>
              <div className={styles.invitePhotos}>
                {photoUrls.map((photo, index) => (
                  <Image
                    key={index}
                    className={styles.invitePhoto}
                    src={photo}
                    alt={`Celebration photo ${index + 1}`}
                    unoptimized
                    width={400}
                    height={300}
                  />
                ))}
              </div>
            </section>
          )}
          {maps && (
            <section>
              <h3>Venue</h3>
              {location && <p>{location}</p>}
              <a href={maps} target="_blank" rel="noreferrer">
                Open in Maps
              </a>
            </section>
          )}
          {date && (
            <a
              href={`https://calendar.google.com/calendar/render?${new URLSearchParams({
                action: "TEMPLATE",
                text: data.names || template.occasion,
                location,
                dates: [date, new Date(date.getTime() + 3600000)]
                  .map((value) => value.toISOString().replace(/[-:]/g, "").replace(".000", ""))
                  .join("/"),
              })}`}
              target="_blank"
              rel="noreferrer"
            >
              Add an hour to Google Calendar
            </a>
          )}
          {(phone || sample || siteId) && (
            <section>
              <h3>RSVP</h3>
              <form
                className={styles.rsvp}
                onSubmit={async (event) => {
                  event.preventDefault();
                  if (sample) return;
                  const fields = new FormData(event.currentTarget);
                  if (siteId) {
                    setReplyPending(true);
                    setReplyStatus("");
                    try {
                      const key = "slate-invitation-guest:" + siteId;
                      const guestId = localStorage.getItem(key) || crypto.randomUUID();
                      localStorage.setItem(key, guestId);
                      await invitationApi("/" + siteId + "/public/reply", "POST", {
                        guest_id: guestId,
                        name: String(fields.get("name")).trim(),
                        attendance: reply,
                        party: reply === "Can't come" ? 0 : Number(fields.get("party")),
                        note: String(fields.get("note") ?? ""),
                      });
                      setReplyStatus("Your reply is saved.");
                    } catch {
                      setReplyStatus("Your reply could not be saved. Please try again.");
                    } finally {
                      setReplyPending(false);
                    }
                    return;
                  }
                  const message = `RSVP for ${data.names}: ${fields.get("name")} — ${reply}${reply !== "Can't come" ? ` (${fields.get("party")} guests)` : ""}\n${fields.get("note")}`;
                  window.open(
                    `https://wa.me/${phone}?text=${encodeURIComponent(message)}`,
                    "_blank",
                    "noopener,noreferrer",
                  );
                }}
              >
                <label>
                  Your name
                  <input name="name" required maxLength={80} />
                </label>
                <label>
                  Response
                  <select value={reply} onChange={(event) => setReply(event.target.value)}>
                    <option>Coming</option>
                    <option>Maybe</option>
                    <option>Can&apos;t come</option>
                  </select>
                </label>
                {reply !== "Can't come" && (
                  <label>
                    Party size
                    <input name="party" type="number" min={1} max={25} defaultValue={1} required />
                  </label>
                )}
                <label>
                  Note
                  <textarea name="note" maxLength={200} />
                </label>
                <button type="submit" disabled={sample || replyPending}>
                  {siteId ? "Send RSVP" : "Send RSVP on WhatsApp"}
                </button>
                {replyStatus && <p role="status">{replyStatus}</p>}
              </form>
            </section>
          )}
          <button type="button" onClick={() => setOpened(false)}>
            Close invitation
          </button>
        </div>
      )}
    </article>
  );
}

const draftKey = "slate-website-invitation-draft-v1";
const draftSchema = inviteSchema.extend({
  phone: inviteSchema.shape.names,
  coverPhoto: z.string().max(500),
  photos: z.array(z.string().max(500)).max(INVITATION_PHOTO_LIMIT),
  mapUrl: z.string().max(500).optional(),
});
const steps = ["Design", "Details", "Schedule", "Photos", "Share"] as const;
const schedulePresets = ["Haldi", "Mehendi", "Sangeet", "Muhurtham", "Reception"];
const openingLabels = ["Rise into view", "Zoom in", "Fold open", "Slide in", "Reveal"];

type Site = { id: string; design: Invite };
type Reply = { name: string; attendance: string; party: number; note: string };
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
  const [data, setData] = useState(initial);
  const [step, setStep] = useState(0);
  const [restored, setRestored] = useState(false);
  const [occasion, setOccasion] = useState("Wedding");
  const [tone, setTone] = useState("All");
  const [share, setShare] = useState("");
  const [notice, setNotice] = useState<Notice>(null);
  // Phones and tablets show one pane at a time; desktop shows both side by side.
  const [pane, setPane] = useState<"edit" | "preview">("edit");

  useEffect(() => {
    function restoreDraft() {
      try {
        const raw = localStorage.getItem(storageKey);
        if (!raw) return;
        const saved = draftSchema.safeParse(JSON.parse(raw));
        if (!saved.success) return;
        setData(saved.data);
        setOccasion(inviteTemplates[saved.data.template].occasion);
        setRestored(true);
        if (typeof saved.data.names === "string") setSiteId(JSON.parse(raw).siteId ?? "");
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
  function addFunction(name: string) {
    if (data.schedule.length >= 8) return;
    update({ ...data, schedule: [...data.schedule, { name, date: "", venue: "" }] });
  }
  function setFunction(index: number, change: Partial<Invite["schedule"][number]>) {
    update({
      ...data,
      schedule: data.schedule.map((item, position) => (position === index ? { ...item, ...change } : item)),
    });
  }
  function goTo(index: number) {
    setStep(index);
    setNotice(null);
  }

  async function publish() {
    const parsed = inviteSchema.safeParse(data);
    if (
      !parsed.success &&
      parsed.error.issues.some((issue) => issue.path[0] === "coverPhoto" || issue.path[0] === "photos")
    ) {
      setStep(3);
      setNotice({ tone: "danger", text: "Every photo needs a direct link that starts with https://." });
      return;
    }
    if (
      !parsed.success &&
      parsed.error.issues.some((issue) => issue.path[0] === "mapUrl" || issue.path[2] === "mapUrl")
    ) {
      setStep(parsed.error.issues.some((issue) => issue.path[0] === "mapUrl") ? 1 : 2);
      setNotice({
        tone: "danger",
        text: "Map links must start with https://. Fix the link or leave it empty.",
      });
      return;
    }
    if (
      !parsed.success ||
      !data.names.trim() ||
      !indiaTime(data.date) ||
      (data.phone && !/^\+?[1-9]\d{7,14}$/.test(data.phone.replaceAll(" ", "")))
    ) {
      setStep(1);
      setNotice({
        tone: "danger",
        text: "Add the names or event title and the date. For RSVP, the WhatsApp number needs its country code, like +91 98765 43210.",
      });
      return;
    }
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
  const shown = inviteTemplates.filter(
    (template) =>
      (occasion === "All occasions" || template.occasion === occasion) &&
      (tone === "All" || template.tone === tone),
  );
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
                      setData(design);
                      setOccasion(selected ? inviteTemplates[design.template].occasion : "Wedding");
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
                    Schedule: "Schedule",
                    Photos: "Invitation photos",
                    Share: "Publish and share",
                  }[current]
                }
              </h2>
            </div>

            {current === "Design" ? (
              <div className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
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
                </div>
                <p className="text-ink-muted text-sm">
                  {shown.length} {shown.length === 1 ? "design" : "designs"}. Your choice shows in the
                  preview.
                </p>
                <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 2xl:grid-cols-4">
                  {shown.map((template) => {
                    const picked = template.id === data.template;
                    return (
                      <li key={template.id} className="min-w-0">
                        <button
                          type="button"
                          aria-pressed={picked}
                          onClick={() => update({ ...data, template: template.id })}
                          className={cn(
                            "group/design bg-surface focus-visible:ring-ring/50 relative flex w-full min-w-0 flex-col overflow-hidden rounded-xl border text-left transition-[border-color,box-shadow] outline-none focus-visible:ring-3",
                            picked
                              ? "border-rani ring-rani/25 shadow-card ring-3"
                              : "border-line hover:border-burgundy/50 hover:shadow-card",
                          )}
                        >
                          {/* The design's own palette: studio-chosen content, like client-gallery themes. */}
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
                          <span className="block min-w-0 px-3 py-2">
                            <span className="text-ink line-clamp-2 block text-sm leading-snug font-semibold">
                              {template.name}
                            </span>
                            <span className="text-ink-muted block truncate text-xs">
                              {openingLabels[template.opening]}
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
                    label="RSVP WhatsApp number"
                    htmlFor={`${uid}-phone`}
                    hint="With country code, like +91 98765 43210. Leave empty for no RSVP."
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
                <Field label="Message to guests" htmlFor={`${uid}-note`} hint={`${data.note.length}/400`}>
                  <Textarea
                    id={`${uid}-note`}
                    maxLength={400}
                    rows={4}
                    value={data.note}
                    onChange={(event) => update({ ...data, note: event.target.value })}
                  />
                </Field>
              </div>
            ) : null}

            {current === "Schedule" ? (
              <div className="space-y-4">
                {inviteTemplates[data.template].occasion === "Wedding" ? (
                  <div className="space-y-2">
                    <p className="text-ink-soft text-sm">Add a function in one tap:</p>
                    <div className="flex flex-wrap gap-2" aria-label="Wedding schedule presets" role="group">
                      {schedulePresets.map((name) => (
                        <Button
                          key={name}
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={data.schedule.length >= 8}
                          onClick={() => addFunction(name)}
                        >
                          <Plus aria-hidden />
                          {name}
                        </Button>
                      ))}
                    </div>
                  </div>
                ) : null}
                {data.schedule.length === 0 ? (
                  <p className="border-line text-ink-muted rounded-xl border border-dashed px-4 py-6 text-center text-sm">
                    No functions yet. Guests see the schedule in the order you add it.
                  </p>
                ) : (
                  <ol className="space-y-3">
                    {data.schedule.map((event, index) => (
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
                              update({
                                ...data,
                                schedule: data.schedule.filter((_, position) => position !== index),
                              })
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
                            ] as const
                          ).map(([key, label, limit]) => (
                            <Field key={key} label={label} htmlFor={`${uid}-f${index}-${key}`}>
                              <Input
                                id={`${uid}-f${index}-${key}`}
                                value={event[key]}
                                maxLength={limit}
                                onChange={(change) => setFunction(index, { [key]: change.target.value })}
                              />
                            </Field>
                          ))}
                          <EventDate
                            id={`${uid}-f${index}-date`}
                            value={event.date}
                            optional
                            onChange={(date) => setFunction(index, { date })}
                          />
                          <Field
                            label="Map link"
                            htmlFor={`${uid}-f${index}-map`}
                            hint="Optional. Shows a Directions link."
                            className="sm:col-span-2"
                          >
                            <Input
                              id={`${uid}-f${index}-map`}
                              type="url"
                              maxLength={500}
                              value={event.mapUrl ?? ""}
                              onChange={(change) =>
                                setFunction(index, { mapUrl: change.target.value || undefined })
                              }
                            />
                          </Field>
                        </div>
                      </li>
                    ))}
                  </ol>
                )}
                <Button
                  type="button"
                  variant="outline"
                  disabled={data.schedule.length >= 8}
                  onClick={() => addFunction("")}
                >
                  <Plus aria-hidden />
                  Add function
                </Button>
              </div>
            ) : null}

            {current === "Photos" ? (
              <InvitationPhotos uid={uid} data={data} update={update} studio={Boolean(studioId)} />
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
          <p className="text-ink-muted flex items-center gap-1.5 text-xs font-medium">
            <Eye className="text-peacock size-3.5" aria-hidden />
            Live preview, as guests see it
          </p>
          <Invitation key={data.template} data={data} sample />
        </aside>
      </div>
    </div>
  );
}

type GalleryPage = { items: { ref: string; name: string; url: string }[]; has_more: boolean };
const isRef = (value: string) => value.startsWith("gallery:") || value.startsWith("upload:");

/** A date with an optional time: a function without a fixed time shows the date alone. */
function EventDate({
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
        <Input
          id={id}
          type="date"
          value={day}
          onChange={(event) =>
            onChange(event.target.value ? event.target.value + (time ? "T" + time : "") : "")
          }
        />
      </Field>
      <Field label="Time (India)" htmlFor={id + "-time"}>
        <Input
          id={id + "-time"}
          type="time"
          disabled={!day}
          value={time}
          onChange={(event) => onChange(day + (event.target.value ? "T" + event.target.value : ""))}
        />
      </Field>
    </div>
  );
}

function InvitationPhotos({
  uid,
  data,
  update,
  studio,
}: {
  uid: string;
  data: Invite;
  update: (next: Invite) => void;
  studio: boolean;
}) {
  const [offset, setOffset] = useState(0);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const full = data.photos.length >= INVITATION_PHOTO_LIMIT;
  const gallery = useQuery({
    queryKey: ["invitation-booking-photos", data.bookingId, offset],
    enabled: Boolean(studio && data.bookingId),
    queryFn: () =>
      invitationApi(`/booking-photos/${data.bookingId}?offset=${offset}`) as Promise<GalleryPage>,
  });

  async function upload(file: File | undefined, cover: boolean) {
    if (!file) return;
    setPending(true);
    setError("");
    try {
      const body = new FormData();
      body.set("file", file);
      const { ref } = await invitationApi("/photo-upload", "POST", body);
      update(cover ? { ...data, coverPhoto: ref } : { ...data, photos: [...data.photos, ref] });
    } catch {
      setError("The photo couldn't be uploaded. Choose a JPEG, PNG or WebP under 8 MB and try again.");
    } finally {
      setPending(false);
    }
  }

  const thumb = (ref: string) => invitationPhotoUrl(ref, undefined, data.bookingId);
  const uploadButton = (cover: boolean) => (
    <label
      className={cn(
        buttonVariants({ variant: "outline" }),
        "cursor-pointer has-[:disabled]:pointer-events-none has-[:disabled]:opacity-50",
      )}
    >
      <Upload aria-hidden />
      {cover ? "Upload a cover" : "Upload a photo"}
      <input
        type="file"
        className="sr-only"
        accept="image/jpeg,image/png,image/webp"
        disabled={pending || (!cover && full)}
        onChange={(event) => {
          void upload(event.target.files?.[0], cover);
          event.target.value = "";
        }}
      />
    </label>
  );

  return (
    <div className="space-y-5">
      <p className="text-ink-soft text-sm">
        {studio
          ? `Choose a cover and up to ${INVITATION_PHOTO_LIMIT} photos. Guests see them after you publish.`
          : `Add a cover and up to ${INVITATION_PHOTO_LIMIT} photos as direct image links that start with https://.`}
      </p>

      {studio ? (
        <div className="flex flex-wrap gap-2">
          {uploadButton(true)}
          {uploadButton(false)}
        </div>
      ) : null}

      {studio && data.bookingId ? (
        <section aria-labelledby={`${uid}-gallery`} className="space-y-3">
          <h3 id={`${uid}-gallery`} className="text-subsection font-semibold">
            From this booking&apos;s gallery
          </h3>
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
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
              {gallery.data.items.map((photo) => {
                const added = data.photos.includes(photo.ref);
                const cover = data.coverPhoto === photo.ref;
                return (
                  <li
                    key={photo.ref}
                    className={cn(
                      "bg-surface overflow-hidden rounded-xl border",
                      added || cover ? "border-peacock ring-peacock/20 ring-3" : "border-line",
                    )}
                  >
                    <Image
                      src={photo.url}
                      alt={photo.name}
                      unoptimized
                      width={320}
                      height={240}
                      className="aspect-[4/3] w-full object-cover"
                    />
                    <div className="grid grid-cols-2 gap-1 p-1.5">
                      <Button
                        type="button"
                        size="sm"
                        variant={cover ? "secondary" : "ghost"}
                        aria-label={`Use ${photo.name} as cover`}
                        aria-pressed={cover}
                        onClick={() => update({ ...data, coverPhoto: cover ? "" : photo.ref })}
                      >
                        {cover ? <Check aria-hidden /> : null}
                        Cover
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant={added ? "secondary" : "ghost"}
                        aria-label={`Add ${photo.name} to photos`}
                        aria-pressed={added}
                        disabled={full && !added}
                        onClick={() =>
                          update({
                            ...data,
                            photos: added
                              ? data.photos.filter((ref) => ref !== photo.ref)
                              : [...data.photos, photo.ref],
                          })
                        }
                      >
                        {added ? <Check aria-hidden /> : null}
                        Photo
                      </Button>
                    </div>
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
        </section>
      ) : null}

      <section aria-labelledby={`${uid}-chosen`} className="border-line space-y-3 border-t pt-4">
        <h3 id={`${uid}-chosen`} className="text-subsection font-semibold">
          On the invitation
        </h3>
        {isRef(data.coverPhoto) ? (
          <div className="flex items-center gap-3">
            <Image
              src={thumb(data.coverPhoto)}
              alt="Cover photo"
              unoptimized
              width={96}
              height={64}
              className="h-16 w-24 rounded-lg object-cover"
            />
            <span className="text-ink flex-1 text-sm font-medium">Cover photo</span>
            <Button
              type="button"
              size="icon"
              variant="ghost"
              aria-label="Remove cover photo"
              onClick={() => update({ ...data, coverPhoto: "" })}
            >
              <Trash2 aria-hidden />
            </Button>
          </div>
        ) : (
          <Field label="Cover photo link" htmlFor={`${uid}-cover`}>
            <Input
              id={`${uid}-cover`}
              type="url"
              maxLength={500}
              value={data.coverPhoto}
              onChange={(event) => update({ ...data, coverPhoto: event.target.value })}
            />
          </Field>
        )}
        {data.photos.map((photo, index) => (
          <div key={index} className="flex items-end gap-2">
            {isRef(photo) ? (
              <div className="flex flex-1 items-center gap-3">
                <Image
                  src={thumb(photo)}
                  alt={`Photo ${index + 1}`}
                  unoptimized
                  width={96}
                  height={64}
                  className="h-16 w-24 rounded-lg object-cover"
                />
                <span className="text-ink text-sm font-medium">Photo {index + 1}</span>
              </div>
            ) : (
              <Field label={`Photo ${index + 1} link`} htmlFor={`${uid}-p${index}`} className="flex-1">
                <Input
                  id={`${uid}-p${index}`}
                  type="url"
                  maxLength={500}
                  value={photo}
                  onChange={(event) =>
                    update({
                      ...data,
                      photos: data.photos.map((url, i) => (i === index ? event.target.value : url)),
                    })
                  }
                />
              </Field>
            )}
            <Button
              type="button"
              size="icon"
              variant="ghost"
              aria-label={`Remove photo ${index + 1}`}
              onClick={() => update({ ...data, photos: data.photos.filter((_, i) => i !== index) })}
            >
              <Trash2 aria-hidden />
            </Button>
          </div>
        ))}
        <Button
          type="button"
          variant="outline"
          disabled={full}
          onClick={() => update({ ...data, photos: [...data.photos, ""] })}
        >
          <ImagePlus aria-hidden />
          Add photo by link
        </Button>
      </section>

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
    <main className={styles.guest}>
      {data === undefined ? (
        <p>Opening invitation…</p>
      ) : data ? (
        <Invitation key={JSON.stringify(data)} data={data} siteId={siteId} />
      ) : (
        <h1>This invitation link is incomplete or invalid.</h1>
      )}
    </main>
  );
}
