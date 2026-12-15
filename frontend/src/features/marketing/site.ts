import { CalendarRange, Images, ReceiptIndianRupee, ScanFace, type LucideIcon } from "lucide-react";

/**
 * One source for the marketing site's routes, navigation, calls to action and app screenshots,
 * so the header, footer, hub and pages never disagree. Prices are NOT here: they come from
 * `GET /api/v1/plans` (CLAUDE.md: never hardcode prices).
 */

export const CTA = {
  trial: { href: "/register", label: "Start free trial" },
  signIn: { href: "/login", label: "Sign in" },
  talk: { href: "/contact", label: "Talk to us" },
  pricing: { href: "/pricing", label: "See pricing" },
} as const;

export type FeatureSlug = "face-search" | "photo-selection" | "quotations" | "event-dates";

export type FeatureLink = {
  slug: FeatureSlug;
  href: `/features/${FeatureSlug}`;
  name: string;
  /** One line, in the studio owner's words. */
  line: string;
  icon: LucideIcon;
};

/**
 * The four features the site is built around (owner decision 2026-11-17). Each has one page;
 * everything else is listed once, in the table on /features.
 */
export const FEATURES: FeatureLink[] = [
  {
    slug: "face-search",
    href: "/features/face-search",
    name: "Spotlight: AI face search",
    line: "Guests take a selfie and get every photo they appear in. The selfie is deleted right after.",
    icon: ScanFace,
  },
  {
    slug: "photo-selection",
    href: "/features/photo-selection",
    name: "Photo selection",
    line: "The family marks Selected, Important or Remove within your pick limit, before your deadline.",
    icon: Images,
  },
  {
    slug: "quotations",
    href: "/features/quotations",
    name: "Quotation maker",
    line: "Package quotations built from the booking, with versions the family opens from a link.",
    icon: ReceiptIndianRupee,
  },
  {
    slug: "event-dates",
    href: "/features/event-dates",
    name: "Event dates",
    line: "Every function's date, venue and crew, with tentative dates and clash warnings.",
    icon: CalendarRange,
  },
];

export const NAV = [
  { href: "/features", label: "Features" },
  { href: "/for-studios", label: "For studios" },
  { href: "/for-guests", label: "For guests" },
  { href: "/tools", label: "Tools" },
  { href: "/why-studio-slate", label: "Why Studio Slate" },
  { href: "/pricing", label: "Pricing" },
  { href: "/faq", label: "FAQ" },
] as const;

export const FOOTER_GROUPS = [
  {
    title: "Product",
    links: [
      { href: "/features", label: "Features" },
      { href: "/for-studios", label: "For studios" },
      { href: "/for-guests", label: "For guests" },
      { href: "/why-studio-slate", label: "Why Studio Slate" },
      { href: "/pricing", label: "Pricing" },
      { href: "/faq", label: "FAQ" },
    ],
  },
  { title: "Features", links: FEATURES.map((f) => ({ href: f.href, label: f.name })) },
  {
    title: "Get started",
    links: [
      { href: CTA.trial.href, label: CTA.trial.label },
      { href: CTA.signIn.href, label: CTA.signIn.label },
      { href: CTA.talk.href, label: CTA.talk.label },
    ],
  },
] as const;

/**
 * Screenshots of the real app, captured from a demo studio with fictional data by
 * `frontend/scripts/capture-marketing-screens.mjs`. Only pages that never show photos are
 * captured (CLAUDE.md hard rule 1); photo-led screens are drawn in code instead.
 * Desktop shots are 1440×900 at 2×, phone shots 390×844 at 3×.
 */
export type ScreenKey =
  | "dashboard"
  | "bookings"
  | "bookingDetail"
  | "calendar"
  | "quotation"
  | "invoice"
  | "crew"
  | "clients"
  | "todayPhone"
  | "bookingPhone";

export const SCREENS: Record<
  ScreenKey,
  { src: string; width: number; height: number; alt: string; device: "desktop" | "phone" }
> = {
  dashboard: {
    src: "/marketing/screens/dashboard.png",
    width: 2880,
    height: 1800,
    alt: "Studio Slate dashboard with this season's bookings, money due and the next functions",
    device: "desktop",
  },
  bookings: {
    src: "/marketing/screens/bookings.png",
    width: 2880,
    height: 1800,
    alt: "Bookings list showing each wedding's stage, dates and balance",
    device: "desktop",
  },
  bookingDetail: {
    src: "/marketing/screens/booking-detail.png",
    width: 2880,
    height: 1800,
    alt: "A booking with its functions, venues, contact people and assigned crew",
    device: "desktop",
  },
  calendar: {
    src: "/marketing/screens/calendar.png",
    width: 2880,
    height: 1800,
    alt: "Month calendar with every function and tentative dates",
    device: "desktop",
  },
  quotation: {
    src: "/marketing/screens/quotation.png",
    width: 2880,
    height: 1800,
    alt: "Quotation maker with programs, deliverables, add-ons and the total",
    device: "desktop",
  },
  invoice: {
    src: "/marketing/screens/invoice.png",
    width: 2880,
    height: 1800,
    alt: "GST invoice with numbering, tax lines and payments received",
    device: "desktop",
  },
  crew: {
    src: "/marketing/screens/crew.png",
    width: 2880,
    height: 1800,
    alt: "Crew list with roles, phone numbers and day rates",
    device: "desktop",
  },
  clients: {
    src: "/marketing/screens/clients.png",
    width: 2880,
    height: 1800,
    alt: "Clients list with bookings and balances",
    device: "desktop",
  },
  todayPhone: {
    src: "/marketing/screens/today-phone.png",
    width: 1170,
    height: 2532,
    alt: "Today's functions on a phone: venue, time, contact people and crew",
    device: "phone",
  },
  bookingPhone: {
    src: "/marketing/screens/booking-phone.png",
    width: 1170,
    height: 2532,
    alt: "A booking on a phone",
    device: "phone",
  },
};
