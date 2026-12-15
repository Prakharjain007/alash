"use client";

import Image from "next/image";
import { CalendarPlus, ChevronDown, MapPin, MessageCircle } from "lucide-react";
import { useEffect, useId, useState, type CSSProperties } from "react";

import {
  indiaTime,
  invitationPhotoUrl,
  inviteDate,
  inviteTemplates,
  repliesClosed,
  withSections,
  type Invite,
  type Section,
} from "./invite-data";
import styles from "./invite-site.module.css";

/** Where RSVPs go: the studio's invitation site, or the family's WhatsApp for a link-only invitation. */
export type ReplyTo = "site" | "whatsapp";
const ATTENDANCE = ["Coming", "Maybe", "Can't come"] as const;

function csrf() {
  return document.cookie
    .split("; ")
    .find((cookie) => cookie.startsWith("csrf_token="))
    ?.slice(11);
}

/**
 * The invitation as guests see it: a scrolling website with a full-screen cover, a section menu and the
 * sections the family chose. Sizes follow its container, so the editor's preview behaves like a phone.
 */
export function InvitationWebsite({
  data,
  siteId,
  replyTo,
  sample = false,
  screen,
}: {
  data: Invite;
  siteId?: string;
  replyTo: ReplyTo;
  /** A preview: forms are shown but send nothing. */
  sample?: boolean;
  /** Height of one screen, for the cover; a preview passes its frame's height. */
  screen?: string;
}) {
  const uid = useId().replace(/:/g, "");
  const page = withSections(data);
  const template = inviteTemplates[page.template];
  const phone = page.phone.replace(/\D/g, "");
  const cover = invitationPhotoUrl(page.coverPhoto, siteId, page.bookingId);
  const shown = page.sections.filter((section) => visible(section, page, replyTo, sample));
  const menu = shown.filter((section) => section.title.trim());
  const anchor = (id: string) => `${uid}-${id}`;
  const jump = (id: string) =>
    document.getElementById(anchor(id))?.scrollIntoView({ behavior: "smooth", block: "start" });

  return (
    <article
      className={styles.site}
      data-opening={template.opening}
      style={
        {
          "--paper": template.paper,
          "--ink": template.ink,
          "--accent": template.accent,
          ...(screen ? { "--screen": screen } : {}),
        } as CSSProperties
      }
    >
      <header className={styles.hero} data-photo={cover ? "" : undefined}>
        {cover ? (
          <Image className={styles.heroPhoto} src={cover} alt="" unoptimized fill sizes="100vw" priority />
        ) : null}
        <div className={styles.heroText}>
          <p className={styles.occasion}>{template.occasion}</p>
          <h1>{page.names || "Your celebration"}</h1>
          {page.date ? <p className={styles.heroDate}>{inviteDate(page.date)}</p> : null}
          {page.venue ? <p>{page.venue}</p> : null}
          {shown.length ? (
            <button type="button" className={styles.scrollCue} onClick={() => jump(shown[0].id)}>
              Open the invitation
              <ChevronDown aria-hidden />
            </button>
          ) : null}
        </div>
      </header>

      {menu.length > 1 ? (
        <nav className={styles.menu} aria-label="Invitation sections">
          {menu.map((section) => (
            <button key={section.id} type="button" onClick={() => jump(section.id)}>
              {section.title}
            </button>
          ))}
        </nav>
      ) : null}

      {shown.map((section, index) => (
        <section
          key={section.id}
          id={anchor(section.id)}
          className={styles.band}
          data-tint={index % 2 === 1 ? "" : undefined}
          aria-label={section.title.trim() || undefined}
        >
          <div className={styles.inner}>
            {section.title.trim() ? <h2>{section.title}</h2> : null}
            <SectionBody section={section} page={page} siteId={siteId} replyTo={replyTo} sample={sample} />
          </div>
        </section>
      ))}

      <footer className={styles.footer}>
        <p className={styles.footerNames}>{page.names || template.occasion}</p>
        {page.date ? <p>{inviteDate(page.date)}</p> : null}
        {phone && replyTo === "site" ? (
          <a href={`https://wa.me/${phone}`} target="_blank" rel="noreferrer">
            <MessageCircle aria-hidden />
            Questions? Message the family
          </a>
        ) : null}
      </footer>
    </article>
  );
}

/** Sections with nothing to show stay off the guest page; a preview keeps the RSVP form visible. */
function visible(section: Section, page: Invite, replyTo: ReplyTo, sample: boolean) {
  switch (section.kind) {
    case "text":
      return Boolean(section.title.trim() || section.body.trim());
    case "photos":
      return section.photos.some(Boolean);
    case "schedule":
      return page.schedule.some((event) => event.name.trim());
    case "venue":
      return Boolean(page.venue || page.address || page.mapUrl);
    case "countdown":
      return Boolean(indiaTime(page.date));
    case "rsvp":
      return sample || replyTo === "site" || Boolean(page.phone.replace(/\D/g, ""));
  }
}

function SectionBody({
  section,
  page,
  siteId,
  replyTo,
  sample,
}: {
  section: Section;
  page: Invite;
  siteId?: string;
  replyTo: ReplyTo;
  sample: boolean;
}) {
  switch (section.kind) {
    case "text":
      return (
        <div className={styles.prose}>
          {section.body
            .split(/\n{2,}/)
            .filter((paragraph) => paragraph.trim())
            .map((paragraph, index) => (
              <p key={index}>{paragraph}</p>
            ))}
        </div>
      );
    case "photos": {
      const urls = section.photos
        .map((photo) => invitationPhotoUrl(photo, siteId, page.bookingId))
        .filter(Boolean);
      return (
        <div className={styles.photos} data-layout={section.layout}>
          {urls.map((url, index) => (
            <Image
              key={url + index}
              src={url}
              alt={`${section.title || "Photo"} ${index + 1}`}
              unoptimized
              width={1200}
              height={800}
            />
          ))}
        </div>
      );
    }
    case "schedule":
      return (
        <ol className={styles.timeline}>
          {page.schedule
            .filter((event) => event.name.trim())
            .map((event, index) => (
              <li key={index}>
                <p className={styles.eventName}>{event.name}</p>
                <p>{[inviteDate(event.date), event.venue].filter(Boolean).join(" · ")}</p>
                {event.mapUrl?.startsWith("https://") ? (
                  <a href={event.mapUrl} target="_blank" rel="noreferrer">
                    Directions
                  </a>
                ) : null}
              </li>
            ))}
        </ol>
      );
    case "venue":
      return <Venue page={page} />;
    case "countdown":
      return <Countdown date={page.date} />;
    case "rsvp":
      return <Rsvp section={section} page={page} siteId={siteId} replyTo={replyTo} sample={sample} />;
  }
}

function Venue({ page }: { page: Invite }) {
  const location = [page.venue, page.address].filter(Boolean).join(", ");
  const date = indiaTime(page.date);
  const maps = page.mapUrl?.startsWith("https://")
    ? page.mapUrl
    : `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(location)}`;
  const calendar =
    date &&
    `https://calendar.google.com/calendar/render?${new URLSearchParams({
      action: "TEMPLATE",
      text: page.names || "Celebration",
      location,
      dates: [date, new Date(date.getTime() + 3 * 3600000)]
        .map((value) => value.toISOString().replace(/[-:]/g, "").replace(".000", ""))
        .join("/"),
    })}`;
  return (
    <div className={styles.venue}>
      {page.venue ? <p className={styles.eventName}>{page.venue}</p> : null}
      {page.address ? <p>{page.address}</p> : null}
      <div className={styles.actions}>
        <a className={styles.button} href={maps} target="_blank" rel="noreferrer">
          <MapPin aria-hidden />
          Open in Maps
        </a>
        {calendar ? (
          <a className={styles.buttonQuiet} href={calendar} target="_blank" rel="noreferrer">
            <CalendarPlus aria-hidden />
            Add to calendar
          </a>
        ) : null}
      </div>
    </div>
  );
}

function Countdown({ date }: { date: string }) {
  const [now, setNow] = useState(0);
  useEffect(() => {
    const tick = () => setNow(Date.now());
    const first = window.setTimeout(tick, 0);
    const timer = window.setInterval(tick, 1000);
    return () => {
      window.clearTimeout(first);
      window.clearInterval(timer);
    };
  }, []);
  const target = indiaTime(date)?.getTime() ?? 0;
  const left = now ? Math.max(0, Math.floor((target - now) / 1000)) : 0;
  if (now && left === 0) return <p className={styles.prose}>The celebration has begun.</p>;
  return (
    <div className={styles.countdown} role="timer" aria-label="Time until the celebration">
      {(
        [
          [Math.floor(left / 86400), "Days"],
          [Math.floor(left / 3600) % 24, "Hours"],
          [Math.floor(left / 60) % 60, "Minutes"],
          [left % 60, "Seconds"],
        ] as const
      ).map(([value, label]) => (
        <span key={label}>
          <strong>{now ? String(value).padStart(2, "0") : "--"}</strong>
          {label}
        </span>
      ))}
    </div>
  );
}

function Rsvp({
  section,
  page,
  siteId,
  replyTo,
  sample,
}: {
  section: Extract<Section, { kind: "rsvp" }>;
  page: Invite;
  siteId?: string;
  replyTo: ReplyTo;
  sample: boolean;
}) {
  const uid = useId();
  const [attendance, setAttendance] = useState<(typeof ATTENDANCE)[number]>("Coming");
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null);
  const [pending, setPending] = useState(false);
  const phone = page.phone.replace(/\D/g, "");
  const closed = !sample && repliesClosed(section.deadline);
  const by = section.deadline ? inviteDate(section.deadline) : "";

  if (closed) return <p className={styles.prose}>Replies closed on {by}. Thank you.</p>;

  async function submit(form: HTMLFormElement) {
    if (sample) return;
    const fields = new FormData(form);
    const name = String(fields.get("name") ?? "").trim();
    const party = attendance === "Can't come" ? 0 : section.askParty ? Number(fields.get("party")) : 1;
    const note = section.askNote ? String(fields.get("note") ?? "") : "";
    if (replyTo === "whatsapp") {
      const guests = party ? ` (${party} ${party === 1 ? "guest" : "guests"})` : "";
      const message = `RSVP for ${page.names}: ${name} — ${attendance}${guests}${note ? `\n${note}` : ""}`;
      window.open(
        `https://wa.me/${phone}?text=${encodeURIComponent(message)}`,
        "_blank",
        "noopener,noreferrer",
      );
      return;
    }
    setPending(true);
    setStatus(null);
    try {
      const key = "slate-invitation-guest:" + siteId;
      const guestId = localStorage.getItem(key) || crypto.randomUUID();
      localStorage.setItem(key, guestId);
      const token = csrf();
      const response = await fetch(`/api/v1/invitation-sites/${siteId}/public/reply`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token && { "X-CSRF-Token": decodeURIComponent(token) }),
        },
        body: JSON.stringify({ guest_id: guestId, name, attendance, party, note }),
      });
      if (response.status === 409) {
        setStatus({ ok: false, text: "Replies for this invitation have closed." });
      } else if (!response.ok) {
        throw new Error("reply failed");
      } else {
        setStatus({
          ok: true,
          text:
            attendance === "Can't come"
              ? "Thank you for letting us know. You'll be missed."
              : "Thank you! Your reply is saved. Send it again any time to change it.",
        });
      }
    } catch {
      setStatus({ ok: false, text: "Your reply couldn't be saved. Please try again." });
    } finally {
      setPending(false);
    }
  }

  return (
    <form
      className={styles.rsvp}
      onSubmit={(event) => {
        event.preventDefault();
        void submit(event.currentTarget);
      }}
    >
      {by ? <p className={styles.replyBy}>Kindly reply by {by}.</p> : null}
      <label htmlFor={`${uid}-name`}>Your name</label>
      <input id={`${uid}-name`} name="name" required maxLength={80} autoComplete="name" />
      <fieldset>
        <legend>Will you come?</legend>
        <div className={styles.choices}>
          {ATTENDANCE.map((value) => (
            <label key={value} data-on={attendance === value ? "" : undefined}>
              <input
                type="radio"
                name="attendance"
                value={value}
                checked={attendance === value}
                onChange={() => setAttendance(value)}
              />
              {value}
            </label>
          ))}
        </div>
      </fieldset>
      {section.askParty && attendance !== "Can't come" ? (
        <>
          <label htmlFor={`${uid}-party`}>How many of you, including you?</label>
          <input id={`${uid}-party`} name="party" type="number" min={1} max={25} defaultValue={1} required />
        </>
      ) : null}
      {section.askNote ? (
        <>
          <label htmlFor={`${uid}-note`}>A note for the family (optional)</label>
          <textarea id={`${uid}-note`} name="note" maxLength={200} rows={3} />
        </>
      ) : null}
      <button type="submit" className={styles.button} disabled={sample || pending}>
        {pending ? "Sending…" : replyTo === "site" ? "Send my reply" : "Send my reply on WhatsApp"}
      </button>
      {sample && replyTo === "whatsapp" && !phone ? (
        <p className={styles.replyBy}>Add a WhatsApp number in Details so replies reach you.</p>
      ) : null}
      {status ? (
        <p role="status" className={styles.status}>
          {status.text}
        </p>
      ) : null}
    </form>
  );
}
