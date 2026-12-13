"use client";

import Image from "next/image";
import { useEffect, useState, type CSSProperties } from "react";
import {
  emptyInvite,
  indiaTime,
  inviteDate,
  inviteSchema,
  inviteTemplates,
  occasions,
  readInvite,
  type Invite,
} from "./invite-data";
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
const steps = ["Design", "Details", "Schedule", "Photos", "Share"] as const;
const schedulePresets = ["Haldi", "Mehendi", "Sangeet", "Muhurtham", "Reception"];
const openingLabels = ["Rise into view", "Zoom in", "Fold open", "Slide in", "Reveal"];

type Site = { id: string; design: Invite };
type Reply = { name: string; attendance: string; party: number; note: string };

export function InviteMaker({ studioId }: { studioId?: string }) {
  const storageKey = draftKey + (studioId ? ":" + studioId : "");
  const [siteId, setSiteId] = useState("");
  const [sites, setSites] = useState<Site[]>([]);
  const [replies, setReplies] = useState<Reply[] | null>(null);
  const [publishing, setPublishing] = useState(false);
  const [data, setData] = useState(emptyInvite);
  const [step, setStep] = useState<(typeof steps)[number]>("Design");
  const [restored, setRestored] = useState(false);
  const [occasion, setOccasion] = useState("Wedding");
  const [tone, setTone] = useState("All");
  const [share, setShare] = useState("");
  const [status, setStatus] = useState("");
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
        if (active) setSites(result);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [studioId]);

  function addFunction(name: string) {
    if (data.schedule.length >= 8) return;
    update({ ...data, schedule: [...data.schedule, { name, date: "", venue: "" }] });
  }

  const details = [
    ["names", "Names or event title", "text", 100],
    ["date", "Event date and time (India)", "datetime-local", undefined],
    ["venue", "Venue", "text", 120],
    ["address", "Venue address", "text", 180],
    ["phone", "RSVP WhatsApp number with country code", "tel", 20],
  ] as const;
  function update(next: Invite) {
    setData(next);
    try {
      localStorage.setItem(storageKey, JSON.stringify({ ...next, siteId }));
    } catch {
      // Keep the current editor usable if browser storage is unavailable.
    }
    setShare("");
    setStatus("");
  }
  return (
    <div className={styles.workspace}>
      <nav className={styles.mobilePreviewNav} aria-label="Builder navigation">
        <a href="#website-invitation-preview-editor">Edit</a>
        <a href="#website-invitation-preview">Preview</a>
      </nav>
      <form
        id="website-invitation-preview-editor"
        className={styles.editor}
        noValidate
        onSubmit={async (event) => {
          event.preventDefault();
          const parsed = inviteSchema.safeParse(data);
          if (
            !parsed.success &&
            parsed.error.issues.some((issue) => issue.path[0] === "coverPhoto" || issue.path[0] === "photos")
          ) {
            setStep("Photos");
            setStatus("Enter a valid HTTPS link for every photo.");
            return;
          }
          if (
            !parsed.success ||
            !data.names.trim() ||
            !indiaTime(data.date) ||
            (data.phone && !/^\+?[1-9]\d{7,14}$/.test(data.phone.replaceAll(" ", "")))
          ) {
            setStep("Details");
            setStatus(
              "Enter an event title, date and a valid international WhatsApp number if you want RSVP.",
            );
            return;
          }
          const url = new URL("/celebration", window.location.origin);
          if (studioId) {
            setPublishing(true);
            try {
              const saved = await invitationApi(siteId ? "/" + siteId : "", siteId ? "PUT" : "POST", {
                design: parsed.data,
              });
              setSiteId(saved.id);
              setSites((previous) => [
                ...previous.filter((site) => site.id !== saved.id),
                { id: saved.id, design: parsed.data },
              ]);
              try {
                localStorage.setItem(storageKey, JSON.stringify({ ...parsed.data, siteId: saved.id }));
              } catch {}
              url.searchParams.set("site", saved.id);
            } catch {
              setStatus("Could not publish the invitation. Please try again.");
              return;
            } finally {
              setPublishing(false);
            }
          } else {
            url.hash = encodeURIComponent(JSON.stringify(parsed.data));
          }
          setShare(url.href);
          setStatus("Invitation link is ready.");
        }}
      >
        <nav className={styles.inviteSteps} aria-label="Invitation sections">
          {steps.map((section) => (
            <button
              type="button"
              key={section}
              aria-pressed={step === section}
              onClick={() => setStep(section)}
            >
              {section}
            </button>
          ))}
        </nav>
        {studioId && sites.length > 0 && (
          <label>
            Published invitation
            <select
              value={siteId}
              onChange={(event) => {
                const selected = sites.find((site) => site.id === event.target.value);
                setSiteId(selected?.id ?? "");
                setReplies(null);
                setStatus("");
                setShare("");
                setData(selected?.design ?? emptyInvite);
                setOccasion(selected ? inviteTemplates[selected.design.template].occasion : "Wedding");
                try {
                  localStorage.setItem(
                    storageKey,
                    JSON.stringify({ ...(selected?.design ?? emptyInvite), siteId: selected?.id ?? "" }),
                  );
                } catch {}
              }}
            >
              <option value="">New invitation</option>
              {sites.map((site) => (
                <option key={site.id} value={site.id}>
                  {site.design.names}
                </option>
              ))}
            </select>
          </label>
        )}
        {restored && <p className={styles.draftNotice}>Draft restored from this browser.</p>}
        {step === "Design" && (
          <fieldset>
            <legend>Choose a design</legend>
            <div className={styles.fields}>
              <label>
                Occasion
                <select value={occasion} onChange={(event) => setOccasion(event.target.value)}>
                  <option>All occasions</option>
                  {occasions.map((name) => (
                    <option key={name}>{name}</option>
                  ))}
                </select>
              </label>
              <label>
                Colour
                <select value={tone} onChange={(event) => setTone(event.target.value)}>
                  <option>All</option>
                  <option>Light</option>
                  <option>Dark</option>
                </select>
              </label>
            </div>
            <div className={styles.templates}>
              {inviteTemplates
                .filter(
                  (template) =>
                    (occasion === "All occasions" || template.occasion === occasion) &&
                    (tone === "All" || template.tone === tone),
                )
                .map((template) => (
                  <button
                    key={template.id}
                    type="button"
                    style={palette(template)}
                    aria-pressed={template.id === data.template}
                    onClick={() => update({ ...data, template: template.id })}
                  >
                    <span className={styles.templateArt} data-opening={template.opening} aria-hidden="true">
                      <span>{data.names.trim() || template.occasion}</span>
                    </span>
                    <strong>{template.name}</strong>
                    <small>{openingLabels[template.opening]}</small>
                  </button>
                ))}
            </div>
          </fieldset>
        )}
        {step === "Details" && (
          <fieldset>
            <legend>Invitation details</legend>
            <div className={styles.fields}>
              {details.map(([key, label, type, limit]) => (
                <label key={key}>
                  {label}
                  <input
                    type={type}
                    required={key === "names" || key === "date"}
                    maxLength={limit}
                    value={data[key]}
                    onChange={(event) => update({ ...data, [key]: event.target.value })}
                  />
                </label>
              ))}
            </div>
            <label>
              Message to guests
              <textarea
                maxLength={400}
                value={data.note}
                onChange={(event) => update({ ...data, note: event.target.value })}
              />
            </label>
          </fieldset>
        )}
        {step === "Schedule" && (
          <fieldset>
            <legend>Schedule</legend>
            {inviteTemplates[data.template].occasion === "Wedding" && (
              <div className={styles.row} aria-label="Wedding schedule presets">
                {schedulePresets.map((name) => (
                  <button
                    key={name}
                    type="button"
                    disabled={data.schedule.length >= 8}
                    onClick={() => addFunction(name)}
                  >
                    + {name}
                  </button>
                ))}
              </div>
            )}
            {data.schedule.map((event, index) => (
              <div className={styles.line} key={index}>
                <div className={styles.fields}>
                  {(
                    [
                      ["name", "Function", "text", 60],
                      ["date", "Date and time (India)", "datetime-local", undefined],
                      ["venue", "Venue", "text", 120],
                    ] as const
                  ).map(([key, label, type, limit]) => (
                    <label key={key}>
                      {label}
                      <input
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
                    </label>
                  ))}
                </div>
                <button
                  type="button"
                  onClick={() =>
                    update({ ...data, schedule: data.schedule.filter((_, position) => position !== index) })
                  }
                >
                  Remove function
                </button>
              </div>
            ))}
            <button type="button" disabled={data.schedule.length >= 8} onClick={() => addFunction("")}>
              Add function
            </button>
          </fieldset>
        )}
        {step === "Photos" && (
          <fieldset>
            <legend>Invitation photos</legend>
            <p>Add a cover and up to six photos using direct HTTPS image links.</p>
            <label>
              Cover photo URL
              <input
                type="url"
                maxLength={500}
                value={data.coverPhoto}
                onChange={(event) => update({ ...data, coverPhoto: event.target.value })}
              />
            </label>
            {data.photos.map((photo, index) => (
              <div className={styles.fields} key={index}>
                <label>
                  Photo {index + 1} URL
                  <input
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
                </label>
                <button
                  type="button"
                  onClick={() => update({ ...data, photos: data.photos.filter((_, i) => i !== index) })}
                >
                  Remove photo {index + 1}
                </button>
              </div>
            ))}
            <button
              type="button"
              disabled={data.photos.length >= 6}
              onClick={() => update({ ...data, photos: [...data.photos, ""] })}
            >
              Add photo
            </button>
          </fieldset>
        )}
        {step !== "Share" && (
          <button
            className={styles.primary}
            type="button"
            onClick={() => setStep(steps[steps.indexOf(step) + 1])}
          >
            Continue to {steps[steps.indexOf(step) + 1].toLowerCase()}
          </button>
        )}
        {step === "Share" && (
          <>
            <p>
              {studioId
                ? "Publish updates to keep the same guest link."
                : "Anyone with the link can see its details. After editing, share the new link with your guests."}
            </p>
            <button className={styles.primary} type="submit" disabled={publishing}>
              {studioId ? (siteId ? "Publish updates" : "Publish invitation") : "Create invitation link"}
            </button>
            {share && (
              <div className={styles.row}>
                <a href={share} target="_blank" rel="noreferrer">
                  Open invitation
                </a>
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(share);
                      setStatus("Invitation link copied.");
                    } catch {
                      setStatus("Select and copy the invitation link below.");
                    }
                  }}
                >
                  Copy link
                </button>
                <label>
                  Invitation link
                  <input readOnly value={share} onFocus={(event) => event.target.select()} />
                </label>
              </div>
            )}
          </>
        )}
        {step === "Share" && siteId && (
          <fieldset>
            <legend>Guest replies</legend>
            <button
              type="button"
              onClick={async () => {
                try {
                  setReplies(await invitationApi("/" + siteId + "/replies"));
                } catch {
                  setStatus("Could not load guest replies.");
                }
              }}
            >
              {replies ? "Refresh replies" : "View replies"}
            </button>
            {replies && (
              <>
                <p>
                  {replies.filter((r) => r.attendance === "Coming").reduce((sum, r) => sum + r.party, 0)}{" "}
                  people coming
                </p>
                <p>
                  {["Coming", "Maybe", "Can't come"]
                    .map((value) => `${value} ${replies.filter((r) => r.attendance === value).length}`)
                    .join(" � ")}
                </p>
                <ul>
                  {replies.map((r, index) => (
                    <li key={index}>
                      <strong>{r.name}</strong> � {r.attendance} � {r.party}
                      {r.note && <p>{r.note}</p>}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </fieldset>
        )}
        <p role="status">{status}</p>
      </form>
      <aside id="website-invitation-preview" aria-label="Invitation preview">
        <Invitation key={data.template} data={data} sample />
      </aside>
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
