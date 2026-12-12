"use client";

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

function palette(template: (typeof inviteTemplates)[number]) {
  return {
    "--card-paper": template.paper,
    "--card-ink": template.ink,
    "--card-accent": template.accent,
  } as CSSProperties;
}

export function Invitation({ data, sample = false }: { data: Invite; sample?: boolean }) {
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
          {(phone || sample) && (
            <section>
              <h3>RSVP</h3>
              <form
                className={styles.rsvp}
                onSubmit={(event) => {
                  event.preventDefault();
                  if (sample) return;
                  const fields = new FormData(event.currentTarget);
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
                <button type="submit" disabled={sample}>
                  Send RSVP on WhatsApp
                </button>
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

export function InviteMaker() {
  const [data, setData] = useState(emptyInvite);
  const [occasion, setOccasion] = useState("Wedding");
  const [tone, setTone] = useState("All");
  const [share, setShare] = useState("");
  const [status, setStatus] = useState("");
  const details = [
    ["names", "Names or event title", "text", 100],
    ["date", "Event date and time (India)", "datetime-local", undefined],
    ["venue", "Venue", "text", 120],
    ["address", "Venue address", "text", 180],
    ["phone", "RSVP WhatsApp number with country code", "tel", 20],
  ] as const;
  function update(next: Invite) {
    setData(next);
    setShare("");
    setStatus("");
  }
  return (
    <div className={styles.workspace}>
      <form
        className={styles.editor}
        onSubmit={(event) => {
          event.preventDefault();
          const parsed = inviteSchema.safeParse(data);
          if (
            !parsed.success ||
            !data.names.trim() ||
            !indiaTime(data.date) ||
            (data.phone && !/^\+?[1-9]\d{7,14}$/.test(data.phone.replaceAll(" ", "")))
          ) {
            setStatus(
              "Enter an event title, date and a valid international WhatsApp number if you want RSVP.",
            );
            return;
          }
          const url = new URL("/celebration", window.location.origin);
          url.hash = encodeURIComponent(JSON.stringify(parsed.data));
          setShare(url.href);
          setStatus("Invitation link is ready.");
        }}
      >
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
                  {template.name}
                </button>
              ))}
          </div>
        </fieldset>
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
        <fieldset>
          <legend>Schedule</legend>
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
          <button
            type="button"
            disabled={data.schedule.length >= 8}
            onClick={() =>
              update({ ...data, schedule: [...data.schedule, { name: "", date: "", venue: "" }] })
            }
          >
            Add function
          </button>
        </fieldset>
        <p>Anyone with the link can see its details. After editing, share the new link with your guests.</p>
        <button className={styles.primary} type="submit">
          Create invitation link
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
        <p role="status">{status}</p>
      </form>
      <aside aria-label="Invitation preview">
        <Invitation key={data.template} data={data} sample />
      </aside>
    </div>
  );
}

export function SharedInvitation() {
  const [data, setData] = useState<Invite | null | undefined>(undefined);
  useEffect(() => {
    function read() {
      setData(readInvite(window.location.hash));
    }
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);
  return (
    <main className={styles.guest}>
      {data === undefined ? (
        <p>Opening invitation…</p>
      ) : data ? (
        <Invitation key={JSON.stringify(data)} data={data} />
      ) : (
        <h1>This invitation link is incomplete or invalid.</h1>
      )}
    </main>
  );
}
