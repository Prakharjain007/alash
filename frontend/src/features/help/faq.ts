import type { Capability } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";

/** Topics the support team files questions under (set by the API). */
export type HelpTopic = S["QuestionIn"]["topic"];

export type FaqItem = {
  q: string;
  a: string;
  /** The page where this is done. Shown only to people who can open it (`needs`). */
  link?: { href: string; label: string; needs?: Capability };
  /** Listed under "Most asked", which opens first. */
  top?: boolean;
};

export type FaqGroup = {
  id: string;
  /** Where a question from this group goes when it is sent to the Studio Slate team. */
  topic: HelpTopic;
  /** Short: it is a pill, and all of them should fit in two rows. */
  title: string;
  items: FaqItem[];
};

/**
 * Pre-answered questions about the studio app, by topic. Written for the people who use it (owner,
 * manager, staff), not for buyers: the marketing FAQ covers those. Keep answers to how the app
 * behaves today; anything not answered here can be asked from the Help page.
 *
 * Ask Slate answers from the same text: after editing, run `node scripts/export-assistant-help.mjs`.
 */
export const FAQ: FaqGroup[] = [
  {
    id: "start",
    topic: "other",
    title: "Getting started",
    items: [
      {
        q: "What should I set up first?",
        a: "Three things in Settings: your studio's name, logo and contacts in Studio details, your Google Drive so originals have somewhere to go, and a letterhead with GST and UPI details in Quotes and invoices. Then add your first booking.",
        link: { href: "/settings", label: "Open Settings", needs: "studio.manage" },
        top: true,
      },
      {
        q: "I only need to deliver photos. Do I have to fill in a full booking?",
        a: "No. Choose Quick gallery on the Dashboard or Bookings page, enter the couple, the event and its date, and go straight to uploading. You can add the amount, more functions and crew later.",
        link: { href: "/bookings", label: "Open Bookings", needs: "bookings.write" },
      },
      {
        q: "Can I bring in my existing clients?",
        a: "Yes. On a computer, open Clients and choose Import from Excel. Download the template there, fill in one client per row (only the name is needed) and upload it in the same window. Clients whose mobile is already in your list are skipped.",
        link: { href: "/clients", label: "Open Clients", needs: "clients.write" },
      },
      {
        q: "I work alone. Can I hide the crew and team pages?",
        a: "Yes. In Settings, open Alerts and team tools and switch to working on your own. You can turn the team tools back on at any time.",
        link: { href: "/settings", label: "Open Settings", needs: "studio.manage" },
      },
      {
        q: "How do I find something quickly?",
        a: "Press Ctrl K (Cmd K on a Mac) or the search icon, then type a name, a booking number or a page. To ask a question instead, use Ask Slate.",
      },
    ],
  },
  {
    id: "bookings",
    topic: "bookings",
    title: "Bookings",
    items: [
      {
        q: "What's the difference between a query and a booked wedding?",
        a: "A query is a wedding you're still discussing: its dates show on the calendar as tentative and never block crew. Choose Mark as booked once the family confirms; that re-checks date and crew clashes, records the advance and fixes the agreed quotation version.",
        link: { href: "/bookings", label: "Open Bookings" },
        top: true,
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
        q: "How do I turn an enquiry into a booking?",
        a: "Open Leads and choose Turn into booking on the enquiry. It makes the client if needed and opens a new query with their date and message filled in.",
        link: { href: "/leads", label: "Open Leads", needs: "clients.read" },
      },
      {
        q: "How do I add the family's contact people?",
        a: "Each wedding has one or two points of contact (name, phone, relation). Add them in the booking's details; they show on every function of that wedding.",
      },
      {
        q: "How do I block a date or limit functions per day?",
        a: "In Settings, Booking capacity and reminders. Set how many functions you take in a day and add the dates you're closed.",
        link: {
          href: "/settings/availability",
          label: "Open Booking capacity",
          needs: "studio.manage",
        },
      },
    ],
  },
  {
    id: "quotations",
    topic: "billing",
    title: "Quotations",
    items: [
      {
        q: "How do I send a quotation?",
        a: "Open the booking, go to Quotation and build it in the quotation maker (it saves as you type), or upload a PDF or photo of one you made elsewhere. Sending freezes that version, and the family's link shows the latest version you sent.",
        link: { href: "/bookings", label: "Open Bookings", needs: "finance.read" },
        top: true,
      },
      {
        q: "Can the family accept a quotation online?",
        a: "Yes. From their link they can accept it or ask for changes, and you get an alert either way. You then confirm the agreed version. It isn't an e-signature.",
      },
      {
        q: "I changed the booking after sending the quotation. Does the quotation change?",
        a: "No. A sent version never changes by itself. The booking tells you that the two differ, so you can make and send a new version.",
      },
      {
        q: "What happens when a quotation expires?",
        a: "The family's link says it has expired and they can't accept it. The booking warns you as the date gets close, and you can extend it or send them a nudge on WhatsApp.",
      },
      {
        q: "Can I reuse the same package for many weddings?",
        a: "Yes. Save it in Settings, Packages with its price, what's included, deliverables and add-ons. Choosing it on a booking fills the total and starts the first quotation.",
        link: { href: "/settings/packages", label: "Open Packages", needs: "studio.manage" },
      },
    ],
  },
  {
    id: "billing",
    topic: "billing",
    title: "Payments",
    items: [
      {
        q: "Why does billing ask for a passcode?",
        a: "Someone in your studio set a billing passcode so that others using a signed-in computer can't open money screens. It locks again after 15 minutes without use. To change or remove it, go to Settings, Quotes and invoices; you need the current passcode.",
        link: {
          href: "/settings/billing#passcode",
          label: "Open the passcode setting",
          needs: "billing.manage",
        },
        top: true,
      },
      {
        q: "How do I record a payment with a screenshot as proof?",
        a: 'In Billing, Payments, choose Record payment and add the screenshot under Proof of payment. You can also attach the screenshot in Ask Slate and say "Record this payment": it reads the amount, date and UTR and shows you a draft to check first.',
        link: { href: "/billing/payments", label: "Open Payments", needs: "billing.manage" },
        top: true,
      },
      {
        q: "Can the family pay in instalments?",
        a: "Yes. Add a payment plan with due dates on the booking's Money tab. The family sees it on their tracking link and can report \"I've paid\" with a UTR or screenshot; once you approve it, it's recorded as a payment.",
      },
      {
        q: "Can Slate remind families about payments that are due?",
        a: "Yes. Set the days in Settings, Quotes and invoices. Each reminder waits on the booking's Money tab as a ready WhatsApp message you send from your own phone. If your plan includes automatic sending, you can switch that on too. Reminders stop once the instalment is paid.",
        link: { href: "/settings/billing", label: "Open Quotes and invoices", needs: "billing.manage" },
      },
      {
        q: "How do I add GST to an invoice?",
        a: "When you build the invoice, choose a GST preset (18, 12 or 5%) and whether prices are inclusive, exclusive or without GST. Saving a change makes a new version; earlier versions are kept.",
        link: { href: "/billing/invoices", label: "Open Invoices", needs: "billing.manage" },
      },
      {
        q: "How do I correct or refund an invoice I've already issued?",
        a: "Issue a credit note from the invoice, for part or all of it. It lowers what the invoice charges, with its GST, and you can record the refund at the same time. An invoice with a credit note can't be revised or cancelled afterwards.",
        link: { href: "/billing/invoices", label: "Open Invoices", needs: "billing.manage" },
      },
      {
        q: "Where do my letterhead and payment terms come from?",
        a: "Settings, Quotes and invoices. Your logo, address, GSTIN, bank details, payment policy and terms print on quotations and invoices.",
        link: { href: "/settings/billing", label: "Open Quotes and invoices", needs: "billing.manage" },
      },
    ],
  },
  {
    id: "photos",
    topic: "photos",
    title: "Photos",
    items: [
      {
        q: "Where are my original photos kept?",
        a: "In your own Google Drive, in a folder per wedding and function. They go there straight from your browser. Studio Slate keeps only smaller web copies for galleries.",
        link: { href: "/settings/drive", label: "Open Google Drive settings", needs: "media.manage" },
        top: true,
      },
      {
        q: "Can Studio Slate see the rest of my Google Drive?",
        a: "No. It can open only the folders and files it creates for you. Everything else in your Drive stays private.",
      },
      {
        q: "Which photo files can I upload?",
        a: "JPEG, PNG and WebP, and RAW files: CR2, CR3, NEF, ARW, DNG, RAF, ORF and RW2. On a computer you can drop a whole folder, sub-folders included.",
      },
      {
        q: "What happens if my internet drops during an upload?",
        a: "The upload waits and carries on by itself when the connection returns. You can use other pages in the app while it runs. Keep the browser tab open; if it closes or reloads, come back to the booking's Photos tab to continue.",
        top: true,
      },
      {
        q: "My Google Drive is full. What happens?",
        a: "If you've connected more than one Drive and turned on using the next Drive with room, uploads carry on there and you get a note saying where. Otherwise they stop until you free space or connect another account.",
        link: { href: "/settings/drive", label: "Open Google Drive settings", needs: "media.manage" },
      },
      {
        q: "Why is an upload paused until tomorrow?",
        a: "Google lets an account upload about 750 GB a day. When you pass that, the rest waits and continues the next day on its own.",
      },
    ],
  },
  {
    id: "selection",
    topic: "selection",
    title: "Album selection",
    items: [
      {
        q: "How does the family pick album photos?",
        a: "Set a PIN and share the gallery from the booking's Album selection tab. Each person opens their own link and marks photos with the buttons you allow (Selected, Important, Remove), within your pick limit.",
        link: { href: "/galleries", label: "Open Galleries", needs: "media.manage" },
        top: true,
      },
      {
        q: "Can the bride's and groom's families choose separately?",
        a: "Yes. Choose Add a family member under Album selection links. Everyone gets their own link, their picks stay separate, and you see all the marks together under Picks and download.",
      },
      {
        q: "The family submitted too early. Can they change their picks?",
        a: "Yes. On the Album selection tab, open the menu beside that person's name and choose Reopen selection.",
      },
      {
        q: "Where do the picked originals go?",
        a: "Export copies the originals inside your Drive into Selected, Important and With comments folders for each function, plus a Comments file. Export again after picks change and the folders follow. These copies go to the Drive bin after a while to free space, and you're reminded first; your originals stay.",
      },
      {
        q: "Does the family get selection reminders?",
        a: "Yes, on WhatsApp until they submit: at most five, spread over three weeks. You can switch them off for a booking under Buttons and reminders in its Album selection settings.",
      },
      {
        q: "Who can download the full-size photos?",
        a: "Only the couple and the family members you add, and only while you allow it in the booking's download settings. Their originals come from your Drive without a watermark. Guests get web-size copies at most.",
      },
    ],
  },
  {
    id: "guest_ai",
    topic: "guest_ai",
    title: "Spotlight",
    items: [
      {
        q: "How do guests find their photos?",
        a: "Share the wedding's Spotlight link or QR code. A guest aged 18 or older agrees to the notice, takes a selfie, and sees the photos they appear in. The selfie is deleted right after matching.",
        top: true,
      },
      {
        q: "Spotlight is on. Why can't guests open it?",
        a: "The gallery also has to be shared. Open the booking's Spotlight tab: until its links are live, the next step there is to set a PIN or share the gallery.",
      },
      {
        q: "When is a Spotlight credit used?",
        a: "Once per wedding, the first time you switch Spotlight on. It covers every function, guest and photo of that wedding, including photos you add later. Pausing it and switching it back on is free.",
        link: { href: "/settings/plan", label: "See credits left", needs: "studio.manage" },
      },
      {
        q: "Should I turn Spotlight on before or after uploading?",
        a: "Before, if you can. It then reads faces as the photos arrive and finds small faces in group photos best.",
      },
      {
        q: "How long is guests' face data kept?",
        a: "Face data and guest details are deleted automatically when the event expires or is deleted. Searches only ever run within one event.",
      },
    ],
  },
  {
    id: "delivery",
    topic: "shares",
    title: "Delivery",
    items: [
      {
        q: "How do I track albums, films and other deliverables?",
        a: "Add them on the booking's Delivery tab with a status, a due date and who is working on them. The Deliverables page lists every wedding's, late ones first, and the family can follow the ones you choose to show.",
        link: { href: "/deliverables", label: "Open Deliverables" },
      },
      {
        q: "What is a share for?",
        a: "Sending anything that isn't an album or a guest gallery: a few picks, RAW files for an editor, edited exports, a video or a PDF. It's a link that expires, with a PIN if you want one, kept apart from albums and Spotlight.",
        link: { href: "/shares", label: "Open Shares", needs: "media.manage" },
      },
      {
        q: "Which files can I put in a share?",
        a: "Any file, up to 5 GB each. JPEG, PNG and WebP photos show as a gallery; everything else is offered as a download. Originals go straight to the Shares folder in your Google Drive.",
      },
      {
        q: "What happens when a share ends?",
        a: "The link stops working, its web copies are deleted and download links are closed. The originals stay in your Drive.",
      },
      {
        q: "How do I make a digital invitation?",
        a: "Open Invitations, pick a design, fill in the couple's names and events, and preview it. Publish to get a link to send on WhatsApp; guests' RSVPs collect on the invitation's page.",
        link: { href: "/invitations", label: "Open Invitations", needs: "bookings.write" },
      },
    ],
  },
  {
    id: "team",
    topic: "team",
    title: "Team",
    items: [
      {
        q: "What's the difference between team and crew?",
        a: "Team members sign in and work in the app with a role. Crew are your own list of freelancers with their rates, whom you assign to functions; they never sign in.",
        top: true,
      },
      {
        q: "How do I invite a team member?",
        a: "Open Team, choose Invite member, enter their email and pick a role. The link in the email works for 7 days.",
        link: { href: "/team", label: "Open Team", needs: "team.manage" },
      },
      {
        q: "Which role should I give someone?",
        a: "Manager: everything. Photographer and Editor: only the functions they're assigned to. Sales and front desk: enquiries, clients, bookings and quotations. Accountant: invoices, payments, expenses and reports. View only: sees bookings, clients and money but changes nothing.",
      },
      {
        q: "How do I send crew their shoot details?",
        a: "Assign them to the function and save. The booking offers a ready WhatsApp message for each crew member; it opens in your own WhatsApp, so nothing is sent until you tap Send.",
        link: { href: "/crew", label: "Open Crew", needs: "crew.write" },
      },
    ],
  },
  {
    id: "account",
    topic: "account",
    title: "Account",
    items: [
      {
        q: "What can Ask Slate do?",
        a: "Answer how-to questions, look up your bookings, dues and tasks, and draft clients, bookings, payments and expenses from a sentence, a voice note or a screenshot. Nothing is saved until you check the draft and apply it.",
        top: true,
      },
      {
        q: "Can I talk to Ask Slate in Hindi?",
        a: "Yes. You can type or speak in English, Hindi, Tamil, Telugu, Kannada or Malayalam. Open the language bar at the top of the chat to choose the reply language and the spoken language.",
      },
      {
        q: "Where do I see my plan and what's left on it?",
        a: "In Settings, choose View plan. It shows weddings online, Spotlight credits, your renewal and your invoices, and it's where you change plan or buy add-ons.",
        link: { href: "/settings/plan", label: "Open your plan", needs: "studio.manage" },
      },
      {
        q: "Can I download my studio's records?",
        a: "Yes. The owner can download clients, bookings, invoices, payments, expenses and more for Excel in Settings, Data and privacy. Photos stay in your Google Drive.",
        link: { href: "/settings/data", label: "Open Data and privacy", needs: "studio.manage" },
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
  billing: "Quotations, payments and GST",
  photos: "Photos and Google Drive",
  selection: "Album selection",
  guest_ai: "Spotlight",
  shares: "Delivery and shares",
  invitations: "Invitations",
  team: "Team, crew and roles",
  account: "Plan, account and Ask Slate",
  other: "Something else",
};
