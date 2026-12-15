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
const photoUrl = z.union([z.literal(""), z.url({ protocol: /^https$/ }).max(500)]);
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
  note: text(400),
  phone,
  coverPhoto: photoUrl.default(""),
  photos: z.array(photoUrl).max(6).default([]),
  schedule: z
    .array(
      z.object({
        name: text(60),
        date,
        venue: text(120),
        address: text(180).default(""),
        dress: text(80).default(""),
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
