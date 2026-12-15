import { z } from "zod";

export const occasions = [
  "Wedding",
  "Engagement",
  "Reception",
  "Birthday",
  "Baby shower",
  "Naming ceremony",
  "Housewarming",
  "Pooja",
  "Anniversary",
  "Coming of age",
  "Celebration",
] as const;
const palettes = [
  ["Mulberry", "#321d32", "#fff1ef", "#f8b7a2"],
  ["Hibiscus", "#fff0ed", "#4e2429", "#9e3d52"],
  ["Blue Hour", "#1c3049", "#f7f2e5", "#a6d2ee"],
  ["Linden", "#f1f1dc", "#303b28", "#526a40"],
  ["Juniper", "#17362e", "#f9f4dd", "#bbe3a3"],
  ["Apricot", "#ffebcb", "#502f26", "#a04435"],
  ["Inkberry", "#212034", "#f4edff", "#c9b4ef"],
  ["Oyster", "#f1eee7", "#293343", "#4f6783"],
  ["Oxide", "#4c251b", "#fff0d6", "#ffc27a"],
  ["Glacier", "#e3f6f3", "#173e3e", "#336b68"],
] as const;

const compositions = [
  "Aperture",
  "Ribbon",
  "Edition",
  "Orbit",
  "Canopy",
  "Medallion",
  "Margin",
  "Arc",
  "Terrace",
  "Prism",
  "Lyric",
];
export const inviteTemplates = occasions.flatMap((occasion, category) =>
  palettes.map(([name, paper, ink, accent], index) => ({
    id: category * palettes.length + index,
    name: `${name} ${compositions[category]}`,
    occasion,
    paper,
    ink,
    accent,
    tone: index % 2 === 0 ? "Dark" : "Light",
    opening: (category + index) % 5,
  })),
);

const text = (max: number) => z.string().max(max);
const date = z.string().regex(/^(?:\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2})?)?$/);
export const INVITATION_PHOTO_LIMIT = 12;
/** Photos across the whole site, cover included; the API enforces the same number. */
export const SITE_PHOTO_LIMIT = 36;
export const SECTION_LIMIT = 12;
const photoRef = /^(gallery|upload):[0-9a-f-]{36}$/;
const photoUrl = z.union([
  z.literal(""),
  z.url({ protocol: /^https$/ }).max(500),
  z.string().regex(photoRef),
]);

/** An empty value, an https link, or a gallery or upload reference. */
export function isPhotoValue(value: string) {
  return photoUrl.safeParse(value).success;
}

export function invitationPhotoUrl(value: string, siteId?: string, bookingId?: string | null) {
  if (photoRef.test(value)) {
    const ref = encodeURIComponent(value);
    return siteId
      ? `/api/v1/invitation-sites/${siteId}/public/photo/${ref}`
      : `/api/v1/invitation-sites/photo-preview/${ref}${bookingId ? "?booking_id=" + bookingId : ""}`;
  }
  try {
    return new URL(value).protocol === "https:" ? value : "";
  } catch {
    return "";
  }
}
const sectionId = z.string().regex(/^[a-z0-9]{1,12}$/);
const sectionTitle = z.string().max(80).default("");
export const sectionSchema = z.discriminatedUnion("kind", [
  z.object({
    id: sectionId,
    kind: z.literal("text"),
    title: sectionTitle,
    body: z.string().max(1500).default(""),
  }),
  z.object({
    id: sectionId,
    kind: z.literal("photos"),
    title: sectionTitle,
    layout: z.enum(["grid", "stack"]).default("grid"),
    photos: z.array(photoUrl).max(INVITATION_PHOTO_LIMIT).default([]),
  }),
  z.object({ id: sectionId, kind: z.enum(["schedule", "venue", "countdown"]), title: sectionTitle }),
  z.object({
    id: sectionId,
    kind: z.literal("rsvp"),
    title: sectionTitle,
    askParty: z.boolean().default(true),
    askNote: z.boolean().default(true),
    deadline: z
      .string()
      .regex(/^(?:\d{4}-\d{2}-\d{2})?$/)
      .default(""),
  }),
]);
export type Section = z.infer<typeof sectionSchema>;
export type SectionKind = Section["kind"];
/** Kinds that read from the invitation's own details, so each appears once. */
export const SINGLE_KINDS = ["schedule", "venue", "countdown", "rsvp"] as const;

export const SECTION_INFO: Record<SectionKind, { label: string; title: string; hint: string }> = {
  text: { label: "Text", title: "", hint: "A heading and a few paragraphs: your story, a note, dress code." },
  photos: { label: "Photos", title: "Moments", hint: "Up to 12 photos as a grid or one under another." },
  schedule: {
    label: "Schedule",
    title: "Schedule",
    hint: "Every function, with dates, venues and directions.",
  },
  venue: { label: "Venue", title: "Venue", hint: "The main venue with a map and an add-to-calendar link." },
  countdown: {
    label: "Countdown",
    title: "Counting down",
    hint: "Days, hours and minutes to the main date.",
  },
  rsvp: {
    label: "RSVP form",
    title: "Will you join us?",
    hint: "Guests reply with their name and party size.",
  },
};

export function newSectionId() {
  return Math.random().toString(36).slice(2, 10) || "s" + Date.now().toString(36).slice(-8);
}

export function newSection(kind: SectionKind): Section {
  const id = newSectionId();
  const title = SECTION_INFO[kind].title;
  switch (kind) {
    case "text":
      return { id, kind, title, body: "" };
    case "photos":
      return { id, kind, title, layout: "grid", photos: [] };
    case "rsvp":
      return { id, kind, title, askParty: true, askNote: true, deadline: "" };
    default:
      return { id, kind, title };
  }
}

export const inviteSchema = z.object({
  template: z
    .number()
    .int()
    .min(0)
    .max(inviteTemplates.length - 1),
  names: text(100),
  date,
  venue: text(120),
  address: text(180),
  mapUrl: z.union([z.literal(""), z.url({ protocol: /^https$/ }).max(500)]).optional(),
  note: text(400),
  phone: z.string().regex(/^\+?[0-9 ]{0,19}$/),
  bookingId: z.uuid().nullable().optional(),
  coverPhoto: photoUrl.default(""),
  photos: z.array(photoUrl).max(INVITATION_PHOTO_LIMIT).default([]),
  schedule: z
    .array(
      z.object({
        name: text(60),
        date,
        venue: text(120),
        mapUrl: z
          .url({ protocol: /^https$/ })
          .max(500)
          .optional(),
      }),
    )
    .max(8),
  sections: z.array(sectionSchema).max(SECTION_LIMIT).optional(),
});
export type Invite = z.infer<typeof inviteSchema>;
export const emptyInvite: Invite = {
  template: 0,
  names: "",
  date: "",
  venue: "",
  address: "",
  note: "",
  phone: "",
  coverPhoto: "",
  photos: [],
  schedule: [],
  sections: [
    { id: "welcome", kind: "text", title: "", body: "" },
    { id: "countdown", kind: "countdown", title: SECTION_INFO.countdown.title },
    { id: "schedule", kind: "schedule", title: SECTION_INFO.schedule.title },
    { id: "photos", kind: "photos", title: SECTION_INFO.photos.title, layout: "grid", photos: [] },
    { id: "venue", kind: "venue", title: SECTION_INFO.venue.title },
    { id: "rsvp", kind: "rsvp", title: SECTION_INFO.rsvp.title, askParty: true, askNote: true, deadline: "" },
  ],
};

/**
 * Invitations published before sections had a fixed layout: message, schedule, photos, venue and RSVP.
 * This turns one into the same sections, moving its message and photos into them.
 */
export function withSections(invite: Invite): Invite & { sections: Section[] } {
  if (invite.sections) return { ...invite, sections: invite.sections };
  const sections: Section[] = [];
  if (invite.note) sections.push({ id: "welcome", kind: "text", title: "", body: invite.note });
  if (invite.date) sections.push({ id: "countdown", kind: "countdown", title: SECTION_INFO.countdown.title });
  if (invite.schedule.length)
    sections.push({ id: "schedule", kind: "schedule", title: SECTION_INFO.schedule.title });
  if (invite.photos.length)
    sections.push({ id: "photos", kind: "photos", title: "Photos", layout: "grid", photos: invite.photos });
  if (invite.venue || invite.address || invite.mapUrl)
    sections.push({ id: "venue", kind: "venue", title: SECTION_INFO.venue.title });
  sections.push({ id: "rsvp", kind: "rsvp", title: "RSVP", askParty: true, askNote: true, deadline: "" });
  return { ...invite, note: "", photos: [], sections };
}

/** Every photo the site shows, cover first. */
export function sitePhotos(invite: Invite) {
  return [
    invite.coverPhoto,
    ...invite.photos,
    ...(invite.sections ?? []).flatMap((section) => (section.kind === "photos" ? section.photos : [])),
  ].filter(Boolean);
}

/** Replies close at the end of the reply-by day in India. */
export function repliesClosed(deadline: string, now = Date.now()) {
  const end = deadline ? indiaTime(deadline) : null;
  return end ? now >= end.getTime() + 86_400_000 : false;
}

export function readInvite(hash: string) {
  try {
    const result = inviteSchema.safeParse(JSON.parse(decodeURIComponent(hash.slice(1))));
    return result.success ? result.data : null;
  } catch {
    return null;
  }
}

export function indiaTime(date: string) {
  if (!date) return null;
  const parsed = new Date(date.length === 10 ? `${date}T00:00+05:30` : `${date}+05:30`);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

export function inviteDate(date: string) {
  const parsed = indiaTime(date);
  return parsed
    ? new Intl.DateTimeFormat("en-IN", {
        dateStyle: "long",
        ...(date.length > 10 ? { timeStyle: "short" } : {}),
        timeZone: "Asia/Kolkata",
      }).format(parsed)
    : "";
}
