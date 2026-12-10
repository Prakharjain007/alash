/**
 * The studio's own wording for the WhatsApp messages the app drafts. A template is plain text with
 * {tags}; a line whose tag has nothing to show (no balance yet, no pick limit) is dropped, so one
 * template covers every case. Saved wording lives on the studio (`message_templates`); a missing key
 * means our default.
 */

export type TemplateKey =
  | "booking_family"
  | "booking_crew"
  | "payment_reminder"
  | "gallery_selection"
  | "gallery_view"
  | "guest_link";

export type TemplateVars = Partial<Record<TemplateTag, string | null | undefined>>;

export const TEMPLATE_TAGS = [
  "name",
  "studio",
  "booking",
  "functions",
  "date",
  "venue",
  "total",
  "received",
  "balance",
  "instalment",
  "due",
  "upi",
  "link",
  "code",
  "deadline",
  "picks",
  "contact",
] as const;
export type TemplateTag = (typeof TEMPLATE_TAGS)[number];

export const TAG_HELP: Record<TemplateTag, string> = {
  name: "First name of the person you send it to",
  studio: "Your studio name",
  booking: "Booking or gallery title",
  functions: "One line per function: name, date, time, venue",
  date: "First function date",
  venue: "First function venue",
  total: "Booking total",
  received: "Amount received",
  balance: "Balance due (for an instalment reminder: what is still due on it)",
  instalment: "The instalment being reminded about",
  due: "That instalment's due date",
  upi: "UPI pay link for exactly the amount due (India)",
  link: "The gallery, guest or booking link",
  code: "Guest event code",
  deadline: "Selection deadline",
  picks: "Pick limit",
  contact: "Contact on the day (name, relation, phone)",
};

export const TEMPLATES: { key: TemplateKey; title: string; when: string; tags: TemplateTag[] }[] = [
  {
    key: "booking_family",
    title: "Booking confirmation to the family",
    when: "After you save a booking, from Share booking",
    tags: ["name", "studio", "booking", "functions", "date", "venue", "total", "received", "balance"],
  },
  {
    key: "booking_crew",
    title: "Booking details to crew",
    when: "From Share booking, one message per crew member",
    tags: ["name", "studio", "booking", "functions", "contact"],
  },
  {
    key: "payment_reminder",
    title: "Payment reminder",
    when: "From Money owed in Reports, and each instalment reminder on a booking's Money tab",
    tags: ["name", "studio", "booking", "total", "received", "balance", "instalment", "due", "upi", "link"],
  },
  {
    key: "gallery_selection",
    title: "Selection link",
    when: "When you share a gallery for choosing photos",
    tags: ["name", "studio", "booking", "link", "picks", "deadline"],
  },
  {
    key: "gallery_view",
    title: "View-only link",
    when: "When you share a gallery to look at",
    tags: ["name", "studio", "booking", "link"],
  },
  {
    key: "guest_link",
    title: "Guest selfie link",
    when: "When you share the guest link for an event",
    tags: ["studio", "booking", "link", "code"],
  },
];

export const DEFAULT_TEMPLATES: Record<TemplateKey, string> = {
  booking_family: [
    "Hello {name},",
    "Thank you for booking {studio} for {booking}. Here's what we've noted:",
    "{functions}",
    "Total: {total}",
    "Received: {received}",
    "Balance: {balance}",
    "Please tell us if anything needs changing.",
  ].join("\n"),
  booking_crew: [
    "Hello {name},",
    "{studio} has you on {booking}:",
    "{functions}",
    "Contact on the day: {contact}",
    "Please reply to confirm.",
  ].join("\n"),
  payment_reminder: [
    "Hello {name}, a gentle reminder from {studio}: {balance} is still due. Thank you!",
    "For: {instalment}, due {due}",
    "Pay by UPI: {upi}",
    "Your booking and payment plan: {link}",
  ].join("\n"),
  gallery_selection: [
    "Your photos from {booking} are ready to choose.",
    "{link}",
    "You can pick up to {picks}.",
    "Please finish by {deadline}.",
  ].join("\n"),
  gallery_view: "Here are the photos from {booking}:\n{link}",
  guest_link: "Find your photos from {booking} with a selfie:\n{link}\nEvent code: {code}",
};

const TAG = /\{([a-z_]+)\}/g;

/** Fill a template. Unknown tags stay as typed; a line with an empty known tag is left out. */
export function fillTemplate(template: string, vars: TemplateVars): string {
  const known = new Set<string>(TEMPLATE_TAGS);
  const out: string[] = [];
  for (const line of template.split("\n")) {
    let empty = false;
    const filled = line.replace(TAG, (whole, tag: string) => {
      if (!known.has(tag)) return whole;
      const value = vars[tag as TemplateTag];
      if (value === null || value === undefined || value === "") {
        empty = true;
        return "";
      }
      return value;
    });
    if (!empty) out.push(filled);
  }
  return out.join("\n").trim();
}

/** The studio's wording for `key`, or ours. */
export function templateFor(saved: Record<string, string> | null | undefined, key: TemplateKey): string {
  return saved?.[key] || DEFAULT_TEMPLATES[key];
}

export function firstName(full: string | null | undefined): string {
  return (full ?? "").trim().split(/\s+/)[0] ?? "";
}
