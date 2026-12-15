"use client";

import Image from "next/image";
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
  Sparkles,
  Trash2,
} from "lucide-react";
import { useEffect, useId, useState, type CSSProperties } from "react";

import { CopyButton } from "@/components/shared/copy-button";
import { Field } from "@/components/shared/form-layout";
import { Stepper } from "@/components/shared/stepper";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

import {
  emptyInvite,
  indiaTime,
  inviteDate,
  inviteSchema,
  inviteTemplates,
  occasions,
  readInvite,
  sampleWedding,
  signatures,
  type Invite,
} from "./invite-data";
import { SignatureThumb, WeddingWebsite } from "./invite-website";
import styles from "./makers.module.css";

function isPhotoLink(value: string) {
  try {
    return new URL(value).protocol === "https:";
  } catch {
    return false;
  }
}

function palette(template: (typeof inviteTemplates)[number]) {
  return {
    "--card-paper": template.paper,
    "--card-ink": template.ink,
    "--card-accent": template.accent,
  } as CSSProperties;
}

async function invitationApi(path: string, method = "GET", body?: object) {
  const token = document.cookie
    .split("; ")
    .find((cookie) => cookie.startsWith("csrf_token="))
    ?.slice(11);
  const response = await fetch("/api/v1/invitation-sites" + path, {
    method,
    cache: "no-store",
    headers: {
      ...(body && { "Content-Type": "application/json" }),
      ...(token && { "X-CSRF-Token": decodeURIComponent(token) }),
    },
    body: body && JSON.stringify(body),
  });
  if (!response.ok) throw new Error("The invitation request failed.");
  return response.json();
}

/** Shows a design as guests see it: a signature website, or an invitation card. */
export function Invitation(props: { data: Invite; sample?: boolean; siteId?: string }) {
  const design = inviteTemplates[props.data.template]?.signature;
  return design ? <WeddingWebsite design={design} {...props} /> : <CardInvitation {...props} />;
}

function CardInvitation({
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
          {isPhotoLink(data.coverPhoto) && (
            <Image
              className={styles.invitePhoto}
              src={data.coverPhoto}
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
                    </li>
                  ))}
              </ol>
            </section>
          )}
          {data.photos.some(isPhotoLink) && (
            <section>
              <h3>Photos</h3>
              <div className={styles.invitePhotos}>
                {data.photos.filter(isPhotoLink).map((photo, index) => (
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
          {location && (
            <section>
              <h3>Venue</h3>
              <p>{location}</p>
              <a
                href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(location)}`}
                target="_blank"
                rel="noreferrer"
              >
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
  coverPhoto: inviteSchema.shape.note,
  photos: inviteSchema.shape.note.array().max(6),
});
const steps = ["Design", "Details", "Couple", "Schedule", "Photos", "Share"] as const;
const schedulePresets = ["Haldi", "Mehendi", "Sangeet", "Muhurtham", "Reception"];
const openingLabels = ["Rise into view", "Zoom in", "Fold open", "Slide in", "Reveal"];
function signatureHero(key: string) {
  return signatures.find((design) => design.key === key)?.hero ?? "";
}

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

export function InviteMaker({ studioId }: { studioId?: string }) {
  const uid = useId();
  const storageKey = draftKey + (studioId ? ":" + studioId : "");
  const [siteId, setSiteId] = useState("");
  const [sites, setSites] = useState<Site[]>([]);
  const [replies, setReplies] = useState<Reply[] | null>(null);
  const [loadingReplies, setLoadingReplies] = useState(false);
  const [publishing, setPublishing] = useState<"idle" | "pending" | "success">("idle");
  const [data, setData] = useState(emptyInvite);
  const [step, setStep] = useState(0);
  const [restored, setRestored] = useState(false);
  const [occasion, setOccasion] = useState("Wedding");
  const [tone, setTone] = useState("All");
  const [kind, setKind] = useState<"websites" | "cards">("websites");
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
        setKind(inviteTemplates[saved.data.template].signature ? "websites" : "cards");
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
        if (active) setSites(result);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [studioId]);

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
    update({
      ...data,
      schedule: [...data.schedule, { name, date: "", venue: "", address: "", dress: "" }],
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
      setStep(steps.indexOf("Photos"));
      setNotice({ tone: "danger", text: "Every photo needs a direct link that starts with https://." });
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
  const signature = inviteTemplates[data.template].signature;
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
                      const design = selected?.design ?? emptyInvite;
                      setSiteId(selected?.id ?? "");
                      setReplies(null);
                      setNotice(null);
                      setShare("");
                      setPublishing("idle");
                      setData(design);
                      setOccasion(selected ? inviteTemplates[design.template].occasion : "Wedding");
                      setKind(inviteTemplates[design.template].signature || !selected ? "websites" : "cards");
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
                    Photos: "Invitation photos",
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
                      onChange={(event) => setKind(event.target.value as "websites" | "cards")}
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
                    : `${shown.length} ${shown.length === 1 ? "design" : "designs"}.`}{" "}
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
                        phone: data.phone,
                        coverPhoto: data.coverPhoto,
                        photos: data.photos,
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
                          onClick={() => update({ ...data, template: template.id })}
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
                  <Field label="Date and time (India)" htmlFor={`${uid}-date`} required>
                    <Input
                      id={`${uid}-date`}
                      type="datetime-local"
                      value={data.date}
                      onChange={(event) => update({ ...data, date: event.target.value })}
                    />
                  </Field>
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
              </div>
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
                              ["name", "Function", "text", 60],
                              ["date", "Date and time (India)", "datetime-local", undefined],
                              ["venue", "Venue", "text", 120],
                              ["address", "Venue address", "text", 180],
                              ["dress", "Dress code or colours", "text", 80],
                            ] as const
                          ).map(([key, label, type, limit]) => (
                            <Field key={key} label={label} htmlFor={`${uid}-f${index}-${key}`}>
                              <Input
                                id={`${uid}-f${index}-${key}`}
                                type={type}
                                value={event[key]}
                                maxLength={limit}
                                onChange={(change) =>
                                  update({
                                    ...data,
                                    schedule: data.schedule.map((item, position) =>
                                      position === index ? { ...item, [key]: change.target.value } : item,
                                    ),
                                  })
                                }
                              />
                            </Field>
                          ))}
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
              <div className="space-y-4">
                <p className="text-ink-soft text-sm">
                  Add a cover and up to six photos as direct image links that start with https://.
                </p>
                <Field label="Cover photo link" htmlFor={`${uid}-cover`}>
                  <Input
                    id={`${uid}-cover`}
                    type="url"
                    maxLength={500}
                    value={data.coverPhoto}
                    onChange={(event) => update({ ...data, coverPhoto: event.target.value })}
                  />
                </Field>
                {data.photos.map((photo, index) => (
                  <div key={index} className="flex items-end gap-2">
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
                  disabled={data.photos.length >= 6}
                  onClick={() => update({ ...data, photos: [...data.photos, ""] })}
                >
                  <ImagePlus aria-hidden />
                  Add photo
                </Button>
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
          <p className="text-ink-muted flex items-center gap-1.5 text-xs font-medium">
            <Eye className="text-peacock size-3.5" aria-hidden />
            Live preview, as guests see it
          </p>
          {signature ? (
            <div className="border-line shadow-card max-h-[calc(100svh-7rem)] overflow-y-auto rounded-2xl border">
              <Invitation data={data} sample />
            </div>
          ) : (
            <Invitation key={data.template} data={data} sample />
          )}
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
  if (data && inviteTemplates[data.template]?.signature) {
    return (
      <main>
        <Invitation data={data} siteId={siteId} />
      </main>
    );
  }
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
