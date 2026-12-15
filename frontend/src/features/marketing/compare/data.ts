/**
 * Content for /why-studio-slate. Every Studio Slate claim maps to a Built row in
 * docs/FEATURE_MAP.md. Competitors are named only by category, never by product, and the
 * category facts are written to hold for that kind of tool in general (checked November 2026).
 */

export type Stage = {
  stage: string;
  tools: string[];
  today: string;
  withSlate: string;
};

/** One wedding, in the order it runs. */
export const STAGES: Stage[] = [
  {
    stage: "Enquiry",
    tools: ["WhatsApp chat", "Call log"],
    today:
      "The enquiry sits in a chat. Dates, budget and the family's number get lost under forwarded videos.",
    withSlate:
      "Enquiries from your gallery, Spotlight page and portfolio land as leads. One tap turns a lead into a booking marked Query.",
  },
  {
    stage: "Quotation",
    tools: ["Word file", "PDF on WhatsApp"],
    today: "Each revision is a new file. Nobody is sure which version the family agreed to.",
    withSlate:
      "Start from a package, adjust programs, deliverables and add-ons, and send. Every sent version is frozen and numbered.",
  },
  {
    stage: "Booking and crew",
    tools: ["Excel sheet", "Wall calendar", "Phone calls"],
    today: "You find out two crews are promised the same date when one of them calls on the morning.",
    withSlate:
      "Every function with its date, venue and contact people. Saving warns you about date and crew clashes before you confirm.",
  },
  {
    stage: "Function days",
    tools: ["WhatsApp groups", "Screenshots"],
    today: "Venue, timing and the family's contact are retyped into a group for every function.",
    withSlate:
      "Assign crew to each function and share the details on WhatsApp in one message. Today's agenda fits on a phone.",
  },
  {
    stage: "Invoice and payments",
    tools: ["Billing app", "Notebook", "Bank SMS"],
    today:
      "The advance is in one place, the balance in another, and the GST invoice is made at the end in a rush.",
    withSlate:
      "GST invoices with your numbering, receipts against each payment and an account book per client, behind a billing passcode.",
  },
  {
    stage: "Upload and delivery",
    tools: ["Hard drives", "Drive links", "Courier"],
    today:
      "Thousands of originals are copied by hand. Shared links break or open slowly on the family's phones.",
    withSlate:
      "Upload once. Originals go to your own Google Drive, folder by function, and light copies make the gallery fast.",
  },
  {
    stage: "Album selection",
    tools: ["Screenshots", "Voice notes", "Reminder calls"],
    today:
      "Picks arrive as screenshots from four relatives, over two months, with no idea of the album limit.",
    withSlate:
      "The family marks Selected, Important or Remove within your pick limit and deadline. Several selectors, merged for you.",
  },
  {
    stage: "Guest photos",
    tools: ["Group chats", "Bulk links"],
    today: "Guests ask for their photos one by one, or scroll through the whole wedding to find themselves.",
    withSlate:
      "A QR poster at the venue. Guests take a selfie and get only their photos on WhatsApp. The selfie is deleted right away.",
  },
];

export type Verdict = "yes" | "partial" | "no";
/** A verdict, or a verdict with a short note saying why. */
export type Cell = Verdict | [Verdict, string];
export type Row = { feature: string; cells: [Cell, Cell, Cell, Cell] };
export type Group = { title: string; rows: Row[] };

export const COLUMNS = [
  { name: "Studio Slate", short: "Studio Slate" },
  { name: "Guest photo-sharing apps", short: "Guest photo apps" },
  { name: "Generic CRMs", short: "Generic CRMs" },
  { name: "Spreadsheets + WhatsApp", short: "Sheets + WhatsApp" },
] as const;

export const GROUPS: Group[] = [
  {
    title: "Bookings",
    rows: [
      {
        feature: "Bookings with custom-named functions and 1–2 contact people",
        cells: [
          "yes",
          ["partial", "Ceremony albums only"],
          ["partial", "A generic deal record"],
          ["partial", "Typed by hand"],
        ],
      },
      { feature: "Date and crew clash warnings", cells: ["yes", "no", "no", "no"] },
      {
        feature: "Query and Booked stages, tentative dates",
        cells: ["yes", "no", ["partial", "Sales pipeline stages"], "no"],
      },
      {
        feature: "Crew list with day rates, details shared on WhatsApp",
        cells: ["yes", "no", ["partial", "Contacts only"], ["partial", "Retyped for each function"]],
      },
    ],
  },
  {
    title: "Billing",
    rows: [
      {
        feature: "Quotations from packages, with numbered versions",
        cells: ["yes", "no", ["partial", "Templates, often an add-on"], ["partial", "Separate files"]],
      },
      {
        feature: "GST invoices, receipts and an account book per client",
        cells: ["yes", "no", ["partial", "Often a paid tier"], ["partial", "By hand"]],
      },
      { feature: "Billing passcode that relocks when idle", cells: ["yes", "no", "no", "no"] },
    ],
  },
  {
    title: "Delivery",
    rows: [
      {
        feature: "Selected, Important and Remove, with a pick limit",
        cells: ["yes", "no", "no", ["no", "Screenshots in chat"]],
      },
      { feature: "Several family selectors, merged for you", cells: ["yes", "no", "no", "no"] },
      { feature: "Selection deadline with WhatsApp reminders", cells: ["yes", "no", "no", "no"] },
      { feature: "Watermark applied on the fly", cells: ["yes", ["partial", "Varies"], "no", "no"] },
    ],
  },
  {
    title: "Guests",
    rows: [
      {
        feature: "Spotlight: a guest selfie finds their photos, searched within one event",
        cells: ["yes", ["partial", "Often a paid add-on"], "no", "no"],
      },
      { feature: "Liveness check before matching", cells: ["yes", ["partial", "Rarely"], "no", "no"] },
    ],
  },
  {
    title: "Data and privacy",
    rows: [
      {
        feature: "Originals saved to your own Google Drive",
        cells: ["yes", ["no", "Held on their servers until expiry"], "no", ["partial", "Uploaded by hand"]],
      },
      {
        feature: "Selfie deleted right after matching",
        cells: ["yes", ["partial", "Face data often kept for weeks"], "no", "no"],
      },
      {
        feature: "Roles for owner, manager, photographer and editor",
        cells: ["yes", ["partial", "Host and co-host roles"], "yes", ["no", "Shared passwords"]],
      },
    ],
  },
];

export const OTHERS_STRONGER = [
  {
    who: "Guest photo-sharing apps",
    what: "Let guests shoot on their own phones with disposable-camera looks and run a live slideshow at the venue. Studio Slate delivers your professional photos; it doesn't collect guests' snaps.",
  },
  {
    who: "Generic CRMs",
    what: "Work for any industry and connect to hundreds of other tools. Studio Slate is built for one job, running a wedding studio, and keeps its own bookings, billing and galleries.",
  },
  {
    who: "Spreadsheets and WhatsApp",
    what: "Cost nothing and everyone already knows them. If you shoot a handful of weddings a year, they may be all you need.",
  },
] as const;

export type CostArt = "drive" | "flat" | "light" | "reply";

/** Each point reflects a design decision in CLAUDE.md and docs/STORAGE_DESIGN.md; none promises a price. */
export const COSTS: { art: CostArt; title: string; body: string }[] = [
  {
    art: "drive",
    title: "Originals live in your own Drive",
    body: "RAW and full-size files go straight to your studio's Google Drive, folder by function. We don't hold a second copy, so you aren't paying twice to store the same wedding.",
  },
  {
    art: "flat",
    title: "No charge per photo or per team member",
    body: "Upload the whole wedding and add your manager, photographers and editors. Your plan never counts photos or seats.",
  },
  {
    art: "light",
    title: "Light web copies that open on 4G",
    body: "Each photo gets a small thumbnail and a 2048 px display copy in a modern format. Copies marked Remove are cleared when selection closes, and galleries expire on schedule.",
  },
  {
    art: "reply",
    title: "WhatsApp that starts with the guest",
    body: "Guests message first and get their photos as a reply, so most messages need no paid template. Selection reminders stop at five, spaced over three weeks.",
  },
];
