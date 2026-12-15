"use client";

import Image from "next/image";
import {
  CalendarHeart,
  Flame,
  Gem,
  Hand,
  MapPin,
  Music,
  Phone,
  Shirt,
  Sparkles,
  Sun,
  Wine,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useId, useState, type ReactNode } from "react";

import { websiteFonts } from "./invite-fonts";
import {
  indiaTime,
  invitationPhotoUrl,
  inviteDate,
  signatures,
  type Invite,
  type SignatureKey,
} from "./invite-data";
import styles from "./invite-website.module.css";

type HeroKind = "photo" | "type" | "split" | "arch" | "cutout" | "parallax";

/** What changes between designs besides colour and type (those live in the CSS module). */
const DESIGNS: Record<
  SignatureKey,
  {
    hero: HeroKind;
    eyebrow: string;
    labels: [couple: string, story: string, program: string, rsvp: string];
    rsvpButton: string;
    numbered?: boolean;
  }
> = {
  royal: {
    hero: "photo",
    eyebrow: "Shubh Vivah",
    labels: ["The Couple", "Our Story", "The Celebrations", "Kindly Respond"],
    rsvpButton: "Send RSVP",
  },
  minimal: {
    hero: "type",
    eyebrow: "Together with their families",
    labels: ["The couple", "Our story", "Programme", "RSVP"],
    rsvpButton: "Send RSVP",
  },
  botanical: {
    hero: "type",
    eyebrow: "Please join us to celebrate",
    labels: ["Bride & Groom", "How we met", "The celebrations", "Join us"],
    rsvpButton: "Send RSVP",
  },
  editorial: {
    hero: "split",
    eyebrow: "The Wedding Issue",
    labels: ["The Couple", "The Story", "The Program", "RSVP"],
    rsvpButton: "Send RSVP",
    numbered: true,
  },
  temple: {
    hero: "type",
    eyebrow: "With the blessings of the Almighty",
    labels: ["The Couple", "Our Story", "Muhurtham & More", "Your Presence"],
    rsvpButton: "Send RSVP",
  },
  deco: {
    hero: "arch",
    eyebrow: "The pleasure of your company is requested",
    labels: ["The Couple", "Our Story", "The Programme", "RSVP"],
    rsvpButton: "Send RSVP",
  },
  beach: {
    hero: "photo",
    eyebrow: "We're getting married by the sea",
    labels: ["Meet us", "Our story", "The weekend", "RSVP"],
    rsvpButton: "Send RSVP",
  },
  mughal: {
    hero: "type",
    eyebrow: "A celebration of two hearts",
    labels: ["The Beloveds", "A Tale of Two Hearts", "The Festivities", "Grace Us"],
    rsvpButton: "Send RSVP",
  },
  filmi: {
    hero: "cutout",
    eyebrow: "Coming soon to a mandap near you",
    labels: ["Starring", "The Story So Far", "Show Timings", "Book Your Seat"],
    rsvpButton: "Book my seat",
  },
  cinema: {
    hero: "parallax",
    eyebrow: "A love story",
    labels: ["The Leads", "The Story", "The Program", "RSVP"],
    rsvpButton: "Send RSVP",
  },
};

const EVENT_ICONS: [RegExp, LucideIcon][] = [
  [/haldi|pithi|mangal snan/i, Sun],
  [/meh(e)?ndi|henna/i, Hand],
  [/sangeet|cocktail|party|garba/i, Music],
  [/engage|ring|roka|nischay|nichay|sagai/i, Gem],
  [/reception/i, Wine],
  [/wedding|phera|muhurt|vivah|shaadi|nikah|anand karaj/i, Flame],
];
function eventIcon(name: string) {
  return EVENT_ICONS.find(([pattern]) => pattern.test(name))?.[1] ?? Sparkles;
}

/** First names for the monogram and poster title: from the couple fields, else from "A & B". */
function firstNames(data: Invite): [string, string] {
  const parts = data.names.split(/\s*(?:&|\band\b|\bweds\b|\+)\s*/i).filter(Boolean);
  const bride = data.bride.name.trim().split(/\s+/)[0] || parts[0]?.trim().split(/\s+/)[0] || "";
  const groom = data.groom.name.trim().split(/\s+/)[0] || parts[1]?.trim().split(/\s+/)[0] || "";
  return [bride, groom];
}

function mapsLink(...parts: string[]) {
  const query = parts.filter(Boolean).join(", ");
  return query ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}` : "";
}

function useCountdown(date: Date | null) {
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
  const left = now && date ? Math.max(0, Math.floor((date.getTime() - now) / 1000)) : 0;
  return {
    left,
    days: Math.floor(left / 86400),
    hours: Math.floor(left / 3600) % 24,
    minutes: Math.floor(left / 60) % 60,
  };
}

async function sendReply(siteId: string, body: object) {
  const token = document.cookie
    .split("; ")
    .find((cookie) => cookie.startsWith("csrf_token="))
    ?.slice(11);
  const response = await fetch(`/api/v1/invitation-sites/${siteId}/public/reply`, {
    method: "POST",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(token && { "X-CSRF-Token": decodeURIComponent(token) }),
    },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error("The reply could not be saved.");
}

function Photo({
  src,
  alt,
  className,
  priority,
}: {
  src: string;
  alt: string;
  className?: string;
  priority?: boolean;
}) {
  return (
    <Image
      className={className}
      src={src}
      alt={alt}
      unoptimized
      width={1200}
      height={1500}
      loading={priority ? "eager" : "lazy"}
    />
  );
}

/* ---------- Ornaments (pure SVG/CSS, no images) ---------- */

function JharokhaArch() {
  return (
    <svg className={styles.archFrame} viewBox="0 0 200 260" aria-hidden>
      <path d="M10 255V110C10 50 55 12 100 6c45 6 90 44 90 104v145" />
      <path d="M22 255V114c0-52 38-86 78-92 40 6 78 40 78 92v141" />
      <path d="M100 6c-6 10-6 18 0 26 6-8 6-16 0-26Z" />
    </svg>
  );
}

function Filigree({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 60 60" aria-hidden>
      <path d="M2 58V30C2 14 14 2 30 2h28" />
      <path d="M10 58V34c0-13 11-24 24-24h24" />
      <circle cx="30" cy="30" r="4" />
      <path d="M18 46c6-2 10-6 12-12M46 18c-2 6-6 10-12 12" />
    </svg>
  );
}

function Wreath() {
  // Soft watercolour leaves and blooms: blurred, translucent shapes around a circle.
  const leaves = Array.from({ length: 18 }, (_, index) => index * 20);
  return (
    <svg className={styles.wreath} viewBox="0 0 300 300" aria-hidden>
      <defs>
        <filter id="wc-soft" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="1.6" />
        </filter>
      </defs>
      <g filter="url(#wc-soft)">
        {leaves.map((angle, index) => (
          <ellipse
            key={angle}
            cx="150"
            cy="28"
            rx="9"
            ry="22"
            transform={`rotate(${angle} 150 150) rotate(${index % 2 ? 35 : -35} 150 28)`}
            className={index % 3 === 0 ? styles.leafSage : styles.leafDeep}
          />
        ))}
        {[30, 150, 260].map((angle) => (
          <g key={angle} transform={`rotate(${angle} 150 150)`}>
            <circle cx="150" cy="24" r="17" className={styles.bloomRose} />
            <circle cx="150" cy="24" r="10" className={styles.bloomBlush} />
            <circle cx="172" cy="40" r="10" className={styles.bloomMarigold} />
          </g>
        ))}
      </g>
    </svg>
  );
}

function Gopuram() {
  return (
    <svg className={styles.gopuram} viewBox="0 0 160 150" aria-hidden>
      <path d="M20 145h120M30 145V120h100v25M40 120l6-22h68l6 22M50 98l5-20h50l5 20M58 78l5-18h34l5 18M66 60l4-16h20l4 16M74 44l2-12h8l2 12" />
      <path d="M80 32V18M76 22h8M80 14a3 3 0 1 0 0-.1" />
      <path d="M70 145v-14a10 10 0 0 1 20 0v14" />
    </svg>
  );
}

function Kolam() {
  const dots = [-2, -1, 0, 1, 2].flatMap((x) =>
    [-2, -1, 0, 1, 2].filter((y) => Math.abs(x) + Math.abs(y) <= 2).map((y) => [x, y]),
  );
  return (
    <svg className={styles.kolam} viewBox="-60 -60 120 120" aria-hidden>
      {dots.map(([x, y]) => (
        <circle key={`${x}${y}`} cx={x * 20} cy={y * 20} r="2.4" />
      ))}
      <path d="M0-50C20-30 20-30 0-10-20-30-20-30 0-50ZM0 50C20 30 20 30 0 10-20 30-20 30 0 50ZM-50 0C-30 20-30 20-10 0-30-20-30-20-50 0ZM50 0C30 20 30 20 10 0 30-20 30-20 50 0Z" />
    </svg>
  );
}

function MughalScene() {
  return (
    <svg
      className={styles.miniature}
      viewBox="0 0 320 300"
      role="img"
      aria-label="Illustration of a couple beneath a palace arch"
    >
      <rect x="0" y="0" width="320" height="300" className={styles.mSky} />
      <path d="M40 300V120c0-60 55-100 120-108 65 8 120 48 120 108v180Z" className={styles.mArch} />
      <path d="M60 300V128c0-50 46-86 100-94 54 8 100 44 100 94v172Z" className={styles.mInner} />
      <rect x="110" y="70" width="100" height="70" className={styles.mPalace} />
      <path d="M110 70l50-26 50 26M150 140v-30h20v30" className={styles.mLine} />
      <circle cx="160" cy="44" r="6" className={styles.mGold} />
      {[78, 242].map((x) => (
        <path key={x} d={`M${x} 250c-14-40-8-110 0-150 8 40 14 110 0 150Z`} className={styles.mCypress} />
      ))}
      <ellipse cx="160" cy="272" rx="110" ry="18" className={styles.mPond} />
      {[110, 160, 210].map((x) => (
        <path key={x} d={`M${x} 270c-6-6-6-12 0-16 6 4 6 10 0 16Z`} className={styles.mLotus} />
      ))}
      {/* The couple, in the flat profile style of miniatures. */}
      <g className={styles.mFigure}>
        <circle cx="136" cy="168" r="10" />
        <path d="M124 256c0-40 4-70 12-78 8 8 14 38 16 78Z" className={styles.mBride} />
        <path d="M136 158c10-2 18 4 16 14" className={styles.mVeil} />
      </g>
      <g className={styles.mFigure}>
        <circle cx="184" cy="164" r="10" />
        <path d="M174 156h20l-4-8h-12Z" className={styles.mGold} />
        <path d="M170 256c0-44 6-70 14-80 8 10 12 36 12 80Z" className={styles.mGroom} />
      </g>
    </svg>
  );
}

function Wave() {
  return (
    <svg className={styles.wave} viewBox="0 0 1200 80" preserveAspectRatio="none" aria-hidden>
      <path d="M0 40c150-40 300 40 450 10s300-50 450-10 225 30 300 10v40H0Z" />
    </svg>
  );
}

/* ---------- Sections ---------- */

function Monogram({ data }: { data: Invite }) {
  const [a, b] = firstNames(data);
  return (
    <span className={styles.monogram} aria-hidden>
      {a.charAt(0) || "♥"}
      <span>&amp;</span>
      {b.charAt(0) || "♥"}
    </span>
  );
}

function Hero({ data, design }: { data: Invite; design: SignatureKey }) {
  const { hero, eyebrow } = DESIGNS[design];
  const [a, b] = firstNames(data);
  const photo = data.coverPhoto;
  const title = data.names.trim() || "Your celebration";
  const when = inviteDate(data.date);
  const where = data.venue || data.address;
  const alt = `${title}, cover photo`;

  const names =
    design === "filmi" ? (
      <h1 className={styles.names}>
        {a && b ? (
          <>
            {a} <span>weds</span> {b}
          </>
        ) : (
          title
        )}
      </h1>
    ) : design === "minimal" ? (
      <>
        <Monogram data={data} />
        <h1 className={styles.namesSmall}>{title}</h1>
      </>
    ) : (
      <h1 className={styles.names}>{title}</h1>
    );

  const text = (
    <div className={styles.heroText}>
      {design === "temple" ? <Kolam /> : null}
      <p className={styles.eyebrow}>{eyebrow}</p>
      {names}
      {design === "filmi" ? (
        <p className={styles.tagline}>{data.note || "A love story years in the making"}</p>
      ) : null}
      <p className={styles.heroDate}>
        {when}
        {where ? <span> · {where}</span> : null}
      </p>
      {design === "filmi" ? (
        <p className={styles.credits}>
          Directed by Destiny · Music by the Baraat Band · Catering by Both Families
        </p>
      ) : null}
      {design === "editorial" ? (
        <ul className={styles.coverLines}>
          <li>Inside: {data.schedule.filter((e) => e.name).length || "days of"} celebrations</li>
          <li>Exclusive: how they met</li>
        </ul>
      ) : null}
    </div>
  );

  if (hero === "photo" || hero === "parallax") {
    return (
      <header className={styles.hero} data-hero={hero}>
        {photo ? (
          <Photo className={styles.heroPhoto} src={photo} alt={alt} priority />
        ) : (
          <div className={styles.heroFallback} aria-hidden>
            <Monogram data={data} />
          </div>
        )}
        <div className={styles.heroShade} aria-hidden />
        {design === "royal" ? (
          <>
            <JharokhaArch />
            <Filigree className={styles.cornerTl} />
            <Filigree className={styles.cornerTr} />
          </>
        ) : null}
        {text}
        {design === "beach" ? <Wave /> : null}
      </header>
    );
  }
  if (hero === "split") {
    return (
      <header className={styles.hero} data-hero="split">
        <div className={styles.splitPhoto}>
          {photo ? (
            <Photo className={styles.heroPhoto} src={photo} alt={alt} priority />
          ) : (
            <Monogram data={data} />
          )}
        </div>
        {text}
      </header>
    );
  }
  if (hero === "arch") {
    return (
      <header className={styles.hero} data-hero="arch">
        <div className={styles.sunburst} aria-hidden />
        <div className={styles.archPhoto}>
          {photo ? (
            <Photo className={styles.heroPhoto} src={photo} alt={alt} priority />
          ) : (
            <Monogram data={data} />
          )}
        </div>
        {text}
      </header>
    );
  }
  if (hero === "cutout") {
    return (
      <header className={styles.hero} data-hero="cutout">
        <div className={styles.rays} aria-hidden />
        <div className={styles.cutout}>
          {photo ? (
            <Photo className={styles.heroPhoto} src={photo} alt={alt} priority />
          ) : (
            <Monogram data={data} />
          )}
        </div>
        {text}
      </header>
    );
  }
  return (
    <header className={styles.hero} data-hero="type">
      {design === "botanical" ? <Wreath /> : null}
      {design === "temple" ? <Gopuram /> : null}
      {design === "mughal" ? <MughalScene /> : null}
      {text}
    </header>
  );
}

function SectionTitle({ number, children, id }: { number?: number; children: ReactNode; id: string }) {
  return (
    <h2 className={styles.sectionTitle} id={id}>
      {number ? <span className={styles.sectionNumber}>{String(number).padStart(2, "0")}</span> : null}
      {children}
    </h2>
  );
}

function Countdown({ data }: { data: Invite }) {
  const date = indiaTime(data.date);
  const { left, days, hours, minutes } = useCountdown(date);
  if (!date || !left) return null;
  return (
    <div
      className={styles.countdown}
      role="timer"
      aria-label={`${days} days, ${hours} hours and ${minutes} minutes to go`}
    >
      {(
        [
          [days, "Days"],
          [hours, "Hours"],
          [minutes, "Minutes"],
        ] as const
      ).map(([value, label]) => (
        <span key={label}>
          <strong>{String(value).padStart(2, "0")}</strong>
          {label}
        </span>
      ))}
    </div>
  );
}

function Person({
  who,
  role,
  monogram,
}: {
  who: Invite["bride"];
  role: "bride" | "groom";
  monogram: string;
}) {
  if (!who.name && !who.parents && !who.intro) return null;
  return (
    <article className={styles.person}>
      <span className={styles.portrait} aria-hidden>
        {monogram || "♥"}
      </span>
      <p className={styles.personRole}>{role === "bride" ? "The Bride" : "The Groom"}</p>
      <h3 className={styles.personName}>{who.name}</h3>
      {who.parents ? (
        <p className={styles.parents}>
          {role === "bride" ? "Daughter of " : "Son of "}
          {who.parents}
        </p>
      ) : null}
      {who.intro ? <p>{who.intro}</p> : null}
    </article>
  );
}

function Story({ data, design }: { data: Invite; design: SignatureKey }) {
  const parts = data.story
    .split(/\n\s*\n/)
    .map((part) => part.trim())
    .filter(Boolean);
  const photos = data.photos;
  if (design === "cinema") {
    return (
      <div className={styles.chapters}>
        {parts.map((part, index) => (
          <figure key={index} className={styles.chapter}>
            {photos[index] ? (
              <Photo className={styles.chapterPhoto} src={photos[index]} alt={`Chapter ${index + 1}`} />
            ) : null}
            <figcaption>
              <span>Chapter {index + 1}</span>
              {part}
            </figcaption>
          </figure>
        ))}
      </div>
    );
  }
  return (
    <div className={styles.story}>
      {design === "editorial" && parts[0] ? (
        <blockquote className={styles.pullQuote}>“{parts[0].split(/(?<=[.!?])\s/)[0]}”</blockquote>
      ) : null}
      {parts.map((part, index) => (
        <p key={index}>{part}</p>
      ))}
    </div>
  );
}

function Program({ data, design }: { data: Invite; design: SignatureKey }) {
  const events = data.schedule.filter((event) => event.name.trim());
  return (
    <ol className={styles.program} data-strip={design === "cinema" || undefined}>
      {events.map((event, index) => {
        const Icon = eventIcon(event.name);
        const link = mapsLink(event.venue, event.address);
        return (
          <li key={index} className={styles.event}>
            <span className={styles.ticketNo} aria-hidden>
              {design === "filmi" ? `Show ${index + 1}` : `No. ${String(index + 1).padStart(3, "0")}`}
            </span>
            <span className={styles.eventIcon} aria-hidden>
              <Icon />
            </span>
            <div className={styles.eventBody}>
              <h3>{event.name}</h3>
              {event.date ? (
                <p className={styles.eventDate}>
                  <CalendarHeart aria-hidden />
                  {inviteDate(event.date)}
                </p>
              ) : null}
              {event.venue || event.address ? (
                <p>
                  <MapPin aria-hidden />
                  {[event.venue, event.address].filter(Boolean).join(", ")}
                </p>
              ) : null}
              {event.dress ? (
                <p>
                  <Shirt aria-hidden />
                  Dress code: {event.dress}
                </p>
              ) : null}
              {link ? (
                <a className={styles.eventLink} href={link} target="_blank" rel="noreferrer">
                  Get directions
                </a>
              ) : null}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

function Rsvp({
  data,
  design,
  sample,
  siteId,
  uid,
}: {
  data: Invite;
  design: SignatureKey;
  sample: boolean;
  siteId?: string;
  uid: string;
}) {
  const [reply, setReply] = useState("Coming");
  const [status, setStatus] = useState("");
  const [pending, setPending] = useState(false);
  const events = data.schedule.map((event) => event.name.trim()).filter(Boolean);
  const phone = data.phone.replace(/\D/g, "");
  const button = DESIGNS[design].rsvpButton;

  return (
    <form
      className={styles.rsvp}
      onSubmit={async (event) => {
        event.preventDefault();
        if (sample) return;
        const fields = new FormData(event.currentTarget);
        const coming = reply !== "Can't come";
        const chosen = coming ? fields.getAll("events").map(String) : [];
        const dietary = coming ? String(fields.get("dietary") ?? "") : "";
        const name = String(fields.get("name")).trim();
        const party = coming ? Number(fields.get("party")) : 0;
        const note = String(fields.get("note") ?? "");
        if (siteId) {
          setPending(true);
          setStatus("");
          try {
            const key = "slate-invitation-guest:" + siteId;
            const guestId = localStorage.getItem(key) || crypto.randomUUID();
            localStorage.setItem(key, guestId);
            await sendReply(siteId, {
              guest_id: guestId,
              name,
              attendance: reply,
              party,
              note,
              events: chosen,
              dietary,
            });
            setStatus("Thank you. Your reply is saved.");
          } catch {
            setStatus("Your reply could not be saved. Please try again.");
          } finally {
            setPending(false);
          }
          return;
        }
        const lines = [
          `RSVP for ${data.names}: ${name} — ${reply}${coming ? ` (${party} guests)` : ""}`,
          chosen.length ? `Attending: ${chosen.join(", ")}` : "",
          dietary ? `Food: ${dietary}` : "",
          note,
        ].filter(Boolean);
        window.open(
          `https://wa.me/${phone}?text=${encodeURIComponent(lines.join("\n"))}`,
          "_blank",
          "noopener,noreferrer",
        );
      }}
    >
      <label htmlFor={`${uid}-name`}>Your name</label>
      <input id={`${uid}-name`} name="name" required maxLength={80} autoComplete="name" />
      <label htmlFor={`${uid}-reply`}>Will you join us?</label>
      <select id={`${uid}-reply`} value={reply} onChange={(event) => setReply(event.target.value)}>
        <option>Coming</option>
        <option>Maybe</option>
        <option value="Can't come">Can&apos;t come</option>
      </select>
      {reply !== "Can't come" ? (
        <>
          <label htmlFor={`${uid}-party`}>Number of guests</label>
          <input id={`${uid}-party`} name="party" type="number" min={1} max={25} defaultValue={1} required />
          {events.length > 0 ? (
            <fieldset className={styles.eventChoices}>
              <legend>Events you&apos;ll attend</legend>
              {events.map((name) => (
                <label key={name}>
                  <input type="checkbox" name="events" value={name} defaultChecked />
                  {name}
                </label>
              ))}
            </fieldset>
          ) : null}
          <label htmlFor={`${uid}-diet`}>Food preference</label>
          <select id={`${uid}-diet`} name="dietary" defaultValue="">
            <option value="">No preference</option>
            <option>Vegetarian</option>
            <option>Jain</option>
            <option>Vegan</option>
            <option>Non-vegetarian</option>
          </select>
        </>
      ) : null}
      <label htmlFor={`${uid}-note`}>A message for the couple</label>
      <textarea id={`${uid}-note`} name="note" maxLength={200} rows={3} />
      <button type="submit" className={styles.rsvpButton} disabled={sample || pending}>
        {siteId ? button : `${button} on WhatsApp`}
      </button>
      {sample ? <p className={styles.small}>Guests reply here once the invitation is published.</p> : null}
      {status ? <p role="status">{status}</p> : null}
    </form>
  );
}

/* ---------- The website ---------- */

export function WeddingWebsite({
  data: raw,
  design,
  sample = false,
  siteId,
}: {
  data: Invite;
  design: SignatureKey;
  sample?: boolean;
  siteId?: string;
}) {
  const uid = useId().replace(/:/g, "");
  // Links, gallery photos and uploads all become addresses the browser can load; others drop out.
  const data: Invite = {
    ...raw,
    coverPhoto: invitationPhotoUrl(raw.coverPhoto, siteId, raw.bookingId),
    photos: raw.photos.map((photo) => invitationPhotoUrl(photo, siteId, raw.bookingId)).filter(Boolean),
  };
  const config = DESIGNS[design];
  const [a, b] = firstNames(data);
  const photos = data.photos;
  const storyParts = data.story.split(/\n\s*\n/).filter((part) => part.trim()).length;
  const hasCouple = [data.bride, data.groom].some((p) => p.name || p.parents || p.intro);
  const hasProgram = data.schedule.some((event) => event.name.trim());
  const canReply = Boolean(data.phone.replace(/\D/g, "") || sample || siteId);
  const gallery = design === "cinema" ? photos.slice(storyParts) : photos;
  const location = [data.venue, data.address].filter(Boolean).join(", ");

  // Only sections with content appear, numbered in order for the magazine design.
  const sections = [
    hasCouple && { key: "couple", label: config.labels[0] },
    storyParts > 0 && { key: "story", label: config.labels[1] },
    hasProgram && { key: "program", label: config.labels[2] },
    canReply && { key: "rsvp", label: config.labels[3] },
  ].filter(Boolean) as { key: string; label: string }[];
  const number = (key: string) =>
    config.numbered ? sections.findIndex((s) => s.key === key) + 1 : undefined;
  const anchor = (key: string) => `${uid}-${key}`;

  return (
    <article className={`${websiteFonts} ${styles.site}`} data-design={design} lang="en-IN">
      <Hero data={data} design={design} />

      {sections.length > 1 ? (
        <nav className={styles.nav} aria-label="Invitation sections">
          {sections.map((section) => (
            <button
              key={section.key}
              type="button"
              onClick={() => document.getElementById(anchor(section.key))?.scrollIntoView({ block: "start" })}
            >
              {section.label}
            </button>
          ))}
        </nav>
      ) : null}

      {data.note && design !== "filmi" ? (
        <section className={styles.welcome}>
          <p>{data.note}</p>
        </section>
      ) : null}
      <Countdown data={data} />

      {hasCouple ? (
        <section className={styles.section} aria-labelledby={anchor("couple")}>
          <SectionTitle id={anchor("couple")} number={number("couple")}>
            {config.labels[0]}
          </SectionTitle>
          <div className={styles.couple}>
            <Person who={data.bride} role="bride" monogram={a.charAt(0)} />
            <span className={styles.ampersand} aria-hidden>
              &amp;
            </span>
            <Person who={data.groom} role="groom" monogram={b.charAt(0)} />
          </div>
        </section>
      ) : null}

      {storyParts > 0 ? (
        <section className={styles.section} aria-labelledby={anchor("story")}>
          <SectionTitle id={anchor("story")} number={number("story")}>
            {config.labels[1]}
          </SectionTitle>
          <Story data={data} design={design} />
        </section>
      ) : null}

      {hasProgram ? (
        <section className={styles.section} aria-labelledby={anchor("program")}>
          <SectionTitle id={anchor("program")} number={number("program")}>
            {config.labels[2]}
          </SectionTitle>
          <Program data={data} design={design} />
        </section>
      ) : null}

      {gallery.length > 0 ? (
        <section className={styles.section} aria-label="Photos">
          <div className={styles.gallery}>
            {gallery.map((photo, index) => (
              <Photo
                key={photo + index}
                className={styles.galleryPhoto}
                src={photo}
                alt={`${data.names} photo ${index + 1}`}
              />
            ))}
          </div>
        </section>
      ) : null}

      {location || data.travel ? (
        <section className={styles.section} aria-label={data.travel ? "Venue, travel and stay" : "Venue"}>
          <div className={styles.venue}>
            {location ? (
              <div>
                <h3>The venue</h3>
                <p>{location}</p>
                <a className={styles.eventLink} href={mapsLink(location)} target="_blank" rel="noreferrer">
                  Open in Maps
                </a>
              </div>
            ) : null}
            {data.travel ? (
              <div>
                <h3>Travel &amp; stay</h3>
                {data.travel.split(/\n+/).map((line, index) => (
                  <p key={index}>{line}</p>
                ))}
              </div>
            ) : null}
          </div>
        </section>
      ) : null}

      {canReply ? (
        <section className={styles.section} aria-labelledby={anchor("rsvp")}>
          <SectionTitle id={anchor("rsvp")} number={number("rsvp")}>
            {config.labels[3]}
          </SectionTitle>
          <Rsvp data={data} design={design} sample={sample} siteId={siteId} uid={uid} />
        </section>
      ) : null}

      <footer className={styles.footer}>
        {data.family ? <p className={styles.family}>{data.family}</p> : null}
        {data.contacts.some((c) => c.name || c.phone) ? (
          <ul className={styles.contacts}>
            {data.contacts
              .filter((c) => c.name || c.phone)
              .map((contact, index) => (
                <li key={index}>
                  {contact.name}
                  {contact.phone ? (
                    <a href={`tel:${contact.phone.replace(/[^\d+]/g, "")}`}>
                      <Phone aria-hidden />
                      {contact.phone}
                    </a>
                  ) : null}
                </li>
              ))}
          </ul>
        ) : null}
        {data.hashtag ? <p className={styles.hashtag}>{data.hashtag}</p> : null}
      </footer>
    </article>
  );
}

/** A small poster of a signature design for the picker, drawn in the design's own colours and type. */
export function SignatureThumb({ design, names }: { design: SignatureKey; names: string }) {
  const meta = signatures.find((s) => s.key === design)!;
  return (
    <span className={`${websiteFonts} ${styles.site} ${styles.thumb}`} data-design={design} aria-hidden>
      <span className={styles.thumbEyebrow}>{meta.hero}</span>
      <span className={styles.thumbNames}>{names || "Ananya & Arjun"}</span>
    </span>
  );
}
