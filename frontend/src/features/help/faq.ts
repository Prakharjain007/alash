import {
  CalendarHeart,
  FolderUp,
  Images,
  IndianRupee,
  Mail,
  ScanFace,
  Send,
  Sparkles,
  UsersRound,
  type LucideIcon,
} from "lucide-react";

import type { S } from "@/features/studio-data";

export type HelpTopic = S["QuestionIn"]["topic"];

export type FaqGroup = {
  topic: HelpTopic;
  title: string;
  icon: LucideIcon;
  items: { q: string; a: string }[];
};

/**
 * Pre-answered questions about the studio app, by topic. Written for the people who use it (owner,
 * manager, staff), not for buyers: the marketing FAQ covers those. Keep answers to how the app
 * behaves today; anything not answered here can be asked from the Help page.
 */
export const FAQ: FaqGroup[] = [
  {
    topic: "bookings",
    title: "Bookings and calendar",
    icon: CalendarHeart,
    items: [
      {
        q: "What's the difference between a query and a booked wedding?",
        a: "A query is a wedding you're still discussing: its dates show on the calendar as tentative and never block crew. Mark it as booked once the family confirms; that re-checks date and crew clashes, records the advance and fixes the agreed quotation version.",
      },
      {
        q: "Can I save a function without a date?",
        a: 'Yes. Leave the date empty for "Date to be decided": it skips clash checks and stays off the calendar. Or tick tentative to pencil a date in; its clashes only warn.',
      },
      {
        q: "Why did I get a clash warning?",
        a: "Saving checks whether another function is on the same date, or a crew member is already assigned that day. It warns but never blocks, so you can still save if the clash is fine.",
      },
      {
        q: "How do I add the family's contact people?",
        a: "Each wedding has one or two points of contact (name, phone, relation). Add them in the booking's details; they show on every function of that wedding.",
      },
      {
        q: "How do I send a quotation?",
        a: "Open the booking, go to Quotation and build it in the quotation maker (it saves as you type), or upload a PDF or photo of one you made elsewhere. Sending freezes that version; the family sees the latest sent version on its link and can accept it or ask for changes.",
      },
    ],
  },
  {
    topic: "billing",
    title: "Billing and payments",
    icon: IndianRupee,
    items: [
      {
        q: "Why does billing ask for a passcode?",
        a: "Money screens sit behind a billing passcode so staff on a shared computer can't open them. It locks again after 15 minutes without use.",
      },
      {
        q: "How do I record a payment with a screenshot as proof?",
        a: 'In Billing, Payments, choose Record payment and use Upload screenshot or Take photo under Proof of payment. You can also attach a payment screenshot in the AI assistant and say "Record this payment": it reads the amount, date and UTR, shows you the draft, and attaches the screenshot once you apply it.',
      },
      {
        q: "Can the family pay in instalments?",
        a: "Yes. Add a payment plan with due dates to the booking. The family sees it on their tracking link and can report \"I've paid\" with a screenshot; you approve it and it's recorded as a payment.",
      },
      {
        q: "How do I add GST to an invoice?",
        a: "Choose a GST preset (18, 12 or 5%), and whether prices are inclusive, exclusive or without GST, when you build the invoice. Saving a change makes a new version; earlier versions are kept.",
      },
      {
        q: "Where do my letterhead and payment terms come from?",
        a: "Settings, Billing profile. Your logo, address, GSTIN, bank details, payment policy and terms print on quotations and invoices.",
      },
    ],
  },
  {
    topic: "photos",
    title: "Photos and Google Drive",
    icon: FolderUp,
    items: [
      {
        q: "Where are my original photos kept?",
        a: "In your own Google Drive, in a folder per wedding and function. Studio Slate keeps only web-size copies for galleries; it never holds your originals.",
      },
      {
        q: "My Google Drive is full. What happens?",
        a: "If you've connected more than one Drive and turned on spill-over, uploads carry on in the next Drive with room, and you get an alert. Otherwise uploads stop until you free space or connect another account.",
      },
      {
        q: "Why is an upload paused until tomorrow?",
        a: "Google lets an account upload about 750 GB a day. When a wedding passes that, the rest waits and continues the next day on its own.",
      },
    ],
  },
  {
    topic: "selection",
    title: "Album selection",
    icon: Images,
    items: [
      {
        q: "How does the family pick album photos?",
        a: "Share the gallery with a PIN. Each selector marks photos Selected, Important or Remove, within the pick limit from the package. With more than one selector you get a merged view.",
      },
      {
        q: "Where do the picked originals go?",
        a: "Export copies the originals inside your Drive into Selected, Important and With comments folders per function, plus a Comments file. Re-export follows changed picks.",
      },
      {
        q: "Does the family get reminders?",
        a: "Yes, on WhatsApp: at most five, spaced out over three weeks, so message costs stay low.",
      },
    ],
  },
  {
    topic: "guest_ai",
    title: "Spotlight (guest face search)",
    icon: ScanFace,
    items: [
      {
        q: "How do guests find their photos?",
        a: "Share the event's Spotlight link or QR. A guest agrees to the consent screen, takes a selfie, and sees the photos they appear in. The selfie is deleted right after matching.",
      },
      {
        q: "How long is guests' face data kept?",
        a: "Face data and guest details are deleted automatically when the event expires or is deleted. Search only ever runs within one event.",
      },
    ],
  },
  {
    topic: "shares",
    title: "Shares",
    icon: Send,
    items: [
      {
        q: "What is a share for?",
        a: "Sending anything that isn't an album or a guest gallery: a few picks, RAW files for an editor, edited exports, a video or a PDF. It's a link that expires, optionally with a PIN, kept apart from albums, selection and face search.",
      },
      {
        q: "Which files can I put in a share?",
        a: "Any file. JPEG, PNG and WebP photos show as a gallery; everything else (RAW, PSD, video, ZIP, PDF, up to 5 GB each) is offered as a download. Originals go straight to the Shares folder in your Google Drive.",
      },
      {
        q: "What happens when a share ends?",
        a: "The link stops working, its web copies are deleted and download links are closed. The originals stay in your Drive.",
      },
    ],
  },
  {
    topic: "invitations",
    title: "Invitations",
    icon: Mail,
    items: [
      {
        q: "How do I make a digital invitation?",
        a: "Open Invitations, pick a design, fill in the couple's names and events, and preview it. Publish to get a link to send on WhatsApp; guests' RSVPs collect on the invitation's page.",
      },
    ],
  },
  {
    topic: "team",
    title: "Team, crew and roles",
    icon: UsersRound,
    items: [
      {
        q: "What's the difference between team and crew?",
        a: "Team members sign in and work in the app with a role (owner, manager, photographer, editor and others). Crew are your master list of freelancers you assign to functions; they never sign in.",
      },
      {
        q: "What can a photographer or editor see?",
        a: "Only the bookings and functions they're assigned to, and uploads for those. Money screens stay hidden from them.",
      },
    ],
  },
  {
    topic: "account",
    title: "AI assistant and account",
    icon: Sparkles,
    items: [
      {
        q: "What can the AI assistant do?",
        a: "Answer questions about your studio's data, and draft enquiries, bookings and payments from a sentence, a voice note or a screenshot. It always shows a draft first; nothing is saved until you apply it.",
      },
      {
        q: "How do I switch to the dark theme?",
        a: "Use the theme button at the foot of the sidebar (on a phone, in the menu). Your choice is kept on this device.",
      },
    ],
  },
];

export const TOPIC_LABELS: Record<HelpTopic, string> = {
  bookings: "Bookings and calendar",
  billing: "Billing and payments",
  photos: "Photos and Google Drive",
  selection: "Album selection",
  guest_ai: "Spotlight",
  shares: "Shares",
  invitations: "Invitations",
  team: "Team, crew and roles",
  account: "AI assistant and account",
  other: "Something else",
};
