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
const photoRef = /^(gallery|upload):[0-9a-f-]{36}$/;
const photoUrl = z.union([
  z.literal(""),
  z.url({ protocol: /^https$/ }).max(500),
  z.string().regex(photoRef),
]);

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
