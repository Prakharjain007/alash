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
/**
 * Signature wedding websites: full one-page sites with the couple, story, program and RSVP.
 * Their palettes and fonts are the design itself (studio-chosen content, like gallery themes) and live
 * in invite-website.module.css.
 */
export const signatures = [
  {
    key: "royal",
    name: "Royal Rajput",
    hero: "Full-screen photo",
    paper: "#5b0e14",
    ink: "#fbf6ec",
    accent: "#c9a24b",
  },
  {
    key: "minimal",
    name: "Quiet Minimal",
    hero: "Typography only",
    paper: "#f7f5f0",
    ink: "#222222",
    accent: "#b5654a",
  },
  {
    key: "botanical",
    name: "Watercolour Garden",
    hero: "Illustrated, no photo",
    paper: "#fffbf5",
    ink: "#2f3e2e",
    accent: "#c98b8b",
  },
  {
    key: "editorial",
    name: "Editorial Magazine",
    hero: "Split-screen photo",
    paper: "#ffffff",
    ink: "#111111",
    accent: "#c1272d",
  },
  {
    key: "temple",
    name: "Temple Silk",
    hero: "Pattern-led, no photo",
    paper: "#8b1e2d",
    ink: "#fffdf5",
    accent: "#d4a017",
  },
  {
    key: "deco",
    name: "Art Deco Bombay",
    hero: "Photo in an arch",
    paper: "#0b3d2e",
    ink: "#f3ebdd",
    accent: "#d8b76a",
  },
  {
    key: "beach",
    name: "Goa Beach",
    hero: "Full-screen photo",
    paper: "#f2e3c9",
    ink: "#1f4f4f",
    accent: "#f27f6b",
  },
  {
    key: "mughal",
    name: "Mughal Miniature",
    hero: "Illustrated couple",
    paper: "#f1e6cf",
    ink: "#26323f",
    accent: "#26619c",
  },
  {
    key: "filmi",
    name: "Retro Bollywood",
    hero: "Cut-out photo poster",
    paper: "#3a1c5c",
    ink: "#fff4e0",
    accent: "#ffb000",
  },
  {
    key: "cinema",
    name: "Cinematic Story",
    hero: "Parallax photo",
    paper: "#0e0e12",
    ink: "#f2efea",
    accent: "#e3b66e",
  },
] as const;
export type SignatureKey = (typeof signatures)[number]["key"];

const cardTemplates = occasions.flatMap((occasion, category) =>
  palettes.map(([name, paper, ink, accent], index) => ({
    id: category * palettes.length + index,
    name: `${name} ${compositions[category]}`,
    occasion,
    paper,
    ink,
    accent,
    tone: index % 2 === 0 ? "Dark" : "Light",
    opening: (category + index) % 5,
    signature: undefined as SignatureKey | undefined,
  })),
);
/** Ids 0-109 are cards, 110-119 the signature websites (the API accepts up to 119). */
export const inviteTemplates = [
  ...cardTemplates,
  ...signatures.map((design, index) => ({
    id: cardTemplates.length + index,
    name: design.name,
    occasion: "Wedding" as (typeof occasions)[number],
    paper: design.paper,
    ink: design.ink,
    accent: design.accent,
    tone: "Website",
    opening: 0,
    signature: design.key as SignatureKey | undefined,
  })),
];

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

const phone = z.string().regex(/^\+?[0-9 ]{0,19}$/);
const person = z
  .object({ name: text(60).default(""), parents: text(140).default(""), intro: text(240).default("") })
  .default({ name: "", parents: "", intro: "" });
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
  phone,
  bookingId: z.uuid().nullable().optional(),
  coverPhoto: photoUrl.default(""),
  photos: z.array(photoUrl).max(INVITATION_PHOTO_LIMIT).default([]),
  schedule: z
    .array(
      z.object({
        name: text(60),
        date,
        venue: text(120),
        address: text(180).default(""),
        dress: text(80).default(""),
        mapUrl: z
          .url({ protocol: /^https$/ })
          .max(500)
          .optional(),
      }),
    )
    .max(8),
  bride: person,
  groom: person,
  story: text(1500).default(""),
  travel: text(800).default(""),
  family: text(140).default(""),
  hashtag: text(40).default(""),
  contacts: z
    .array(z.object({ name: text(60), phone }))
    .max(2)
    .default([]),
  sections: z.array(sectionSchema).max(SECTION_LIMIT).optional(),
});
export type Invite = z.infer<typeof inviteSchema>;
export const emptyInvite: Invite = {
  // New drafts start on the first wedding website (Royal Rajput, id 110).
  template: cardTemplates.length,
  names: "",
  date: "",
  venue: "",
  address: "",
  note: "",
  phone: "",
  coverPhoto: "",
  photos: [],
  schedule: [],
  bride: { name: "", parents: "", intro: "" },
  groom: { name: "", parents: "", intro: "" },
  story: "",
  travel: "",
  family: "",
  hashtag: "",
  contacts: [],
  sections: [
    { id: "welcome", kind: "text", title: "", body: "" },
    { id: "countdown", kind: "countdown", title: SECTION_INFO.countdown.title },
    { id: "schedule", kind: "schedule", title: SECTION_INFO.schedule.title },
    { id: "photos", kind: "photos", title: SECTION_INFO.photos.title, layout: "grid", photos: [] },
    { id: "venue", kind: "venue", title: SECTION_INFO.venue.title },
    { id: "rsvp", kind: "rsvp", title: SECTION_INFO.rsvp.title, askParty: true, askNote: true, deadline: "" },
  ],
};

/** The example couple a studio can load to see a design filled in. Every value is made up. */
export const sampleWedding: Invite = {
  template: 110,
  names: "Ananya & Arjun",
  date: "2027-02-14T18:00",
  venue: "Palace Lawns",
  address: "Amer Road, Jaipur",
  note: "Together with our families, we invite you to celebrate our wedding.",
  phone: "",
  coverPhoto: "",
  photos: [],
  schedule: [
    { name: "Haldi", date: "2027-02-12T10:00", venue: "Poolside Lawn", address: "", dress: "Yellow & white" },
    {
      name: "Mehndi",
      date: "2027-02-12T16:00",
      venue: "Garden Courtyard",
      address: "",
      dress: "Green & pastels",
    },
    {
      name: "Sangeet",
      date: "2027-02-13T19:30",
      venue: "Grand Ballroom",
      address: "",
      dress: "Glam / Indo-western",
    },
    {
      name: "Wedding (Pheras)",
      date: "2027-02-14T18:00",
      venue: "Palace Lawns",
      address: "",
      dress: "Traditional",
    },
    { name: "Reception", date: "2027-02-15T20:00", venue: "Crystal Hall", address: "", dress: "Formal" },
  ],
  bride: {
    name: "Ananya Sharma",
    parents: "Mr. Rajesh & Mrs. Meera Sharma, Jaipur",
    intro: "An architect who sketches every city she visits and plans every trip down to the chai stops.",
  },
  groom: {
    name: "Arjun Mehta",
    parents: "Mr. Vikram & Mrs. Kavita Mehta, Mumbai",
    intro: "A product designer, weekend cricketer and the self-appointed DJ at every family function.",
  },
  story:
    "We met at a friend's wedding in Udaipur, both hiding from the dance floor at the same dessert counter.\n\nWhat started as an argument about the best jalebi became five years of long calls, train journeys between Jaipur and Mumbai, and far too many shared playlists.\n\nLast winter, on the terrace where we first met, Arjun asked. Ananya said yes before he finished the question.",
  travel: "",
  family: "With love from the Sharma & Mehta families",
  hashtag: "#AnArjunStory",
  contacts: [],
};

/**
 * Card designs are built from sections; one saved before sections existed gets its message, schedule,
 * photos, venue and RSVP as sections. Signature websites have a fixed layout and ignore sections, which
 * are dropped when one is published so the API keeps its RSVP open.
 */
export function withSections(invite: Invite): Invite & { sections: Section[] } {
  // A website keeps its message and photos; switching it to a card starts from the default page.
  if (inviteTemplates[invite.template]?.signature)
    return { ...invite, sections: invite.sections ?? emptyInvite.sections ?? [] };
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
