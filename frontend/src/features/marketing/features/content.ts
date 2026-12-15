import type { FeatureSlug, ScreenKey } from "@/features/marketing/site";

/**
 * Copy for the four feature pages (the site's focus, owner decision 2026-11-17). Every claim maps
 * to a Built row in docs/FEATURE_MAP.md; features that wait on live credentials (Drive, WhatsApp)
 * are described by what they do. No invented numbers: any figure shown is part of a sample screen.
 * Smaller features are not repeated here: they are listed once, in the table on /features.
 */

export type DrawnScreen = "upload" | "gallery" | "selection" | "guest-phone" | "people";
export type DemoKind = "clash" | "gst" | "selection" | "face-search";

export type Visual =
  { kind: "screen"; screen: ScreenKey } | { kind: "drawn"; drawn: DrawnScreen; device: "desktop" | "phone" };

export type Block = {
  /** How it goes today, in one plain sentence. */
  today: string;
  title: string;
  body: string;
  points: string[];
  visual: Visual;
};

export type FeaturePage = {
  slug: FeatureSlug;
  metaTitle: string;
  metaDescription: string;
  title: string;
  lede: string;
  blocks: Block[];
  demo: { kind: DemoKind; title: string; lede: string };
};

export const FEATURE_PAGES: Record<FeatureSlug, FeaturePage> = {
  "face-search": {
    slug: "face-search",
    metaTitle: "Spotlight: AI face search for wedding guests",
    metaDescription:
      "Guests scan a QR code, take a selfie and get the photos they appear in on WhatsApp. Consent comes first and the selfie is deleted right after the search.",
    title: "Every guest finds their own photos, with a selfie.",
    lede: "Put a QR poster at the venue. Guests sign in, agree to the consent screen, take a selfie and get the photos they appear in. The selfie is deleted the moment the search is done.",
    blocks: [
      {
        today: "Guests ask the studio for their photos for weeks after the reception.",
        title: "A QR poster, and guests serve themselves",
        body: "Print the QR poster for the venue or share the guest link. Guests sign in with WhatsApp or Google, so you know who looked, and nobody needs to install an app.",
        points: [
          "QR poster made from the booking",
          "Sign in with a WhatsApp code or Google",
          "Found photos sent to the guest on WhatsApp",
        ],
        visual: { kind: "drawn", drawn: "guest-phone", device: "phone" },
      },
      {
        today: "Sorting photos by person means hours in a folder.",
        title: "Matched on the originals, so the back row is found too",
        body: "Faces are found on the full-size originals, not the small web copies. Each guest gets their best matches first and possible matches after, and you get a people view of the whole event.",
        points: [
          "Best matches first, possible matches after",
          "A “This is me” check before photos are sent",
          "Search stays inside one wedding, never across weddings",
        ],
        visual: { kind: "drawn", drawn: "people", device: "desktop" },
      },
      {
        today: "Photo apps keep face data for weeks, and families worry about it.",
        title: "Consent first, selfie deleted after",
        body: "Every guest sees a consent screen before anything happens. A blink-and-turn check stops someone using a printed photo, the selfie is deleted right after matching, and the event's face data goes when the event expires or is deleted.",
        points: [
          "Built for India's DPDP Act",
          "Guests can choose “Forget me” at any time",
          "Studio and guest data hosted in India",
        ],
        visual: { kind: "drawn", drawn: "guest-phone", device: "phone" },
      },
    ],
    demo: {
      kind: "face-search",
      title: "Walk through it as a guest",
      lede: "The same steps a guest sees at the reception, without a camera: nothing is captured here.",
    },
  },

  "photo-selection": {
    slug: "photo-selection",
    metaTitle: "Album photo selection for wedding families",
    metaDescription:
      "The family picks Selected, Important or Remove in a fast gallery, within the package's pick limit and before your deadline. Picks land in folders in your Google Drive.",
    title: "The family picks the album. You stop chasing.",
    lede: "Share a private gallery. Every selector marks photos as Selected, Important or Remove, within the pick limit of the package and before the deadline you set. Their picks land in your Google Drive.",
    blocks: [
      {
        today: "Picks come back months late, from four relatives, in four different lists.",
        title: "Selected, Important or Remove, within the limit",
        body: "Each selector marks photos and adds comments. You set the pick limit for the package and a deadline with a timer, invite several family selectors and see their picks merged in one view.",
        points: [
          "A counter that stops at the package's pick limit",
          "Several selectors, merged in one view",
          "WhatsApp reminders, at most five, tapering over three weeks",
        ],
        visual: { kind: "drawn", drawn: "selection", device: "phone" },
      },
      {
        today: "The family scrolls a shared folder and sends photo numbers over WhatsApp.",
        title: "A gallery made for choosing",
        body: "A private gallery opened with a PIN, or the album ID and the shoot date. Photos are watermarked with your studio name as they are shown, and the gallery opens quickly on a low-end Android over 4G.",
        points: [
          "Gallery themes in your studio's style",
          "Your watermark added on the fly, never stored",
          "Selection can be reopened if the family asks",
        ],
        visual: { kind: "drawn", drawn: "gallery", device: "desktop" },
      },
      {
        today: "Originals travel by pen drive, and picks are copied out by hand.",
        title: "Picks land in your Google Drive",
        body: "Your originals are saved to your studio's own Google Drive when you upload. When selection closes, the picks are copied into Selected, Important and With comments folders for each function, ready for the album designer.",
        points: [
          "Folders per wedding and function, made for you",
          "Re-exporting follows changed picks",
          "A selection report as PDF or Excel",
        ],
        visual: { kind: "drawn", drawn: "upload", device: "desktop" },
      },
    ],
    demo: {
      kind: "selection",
      title: "Make a few picks",
      lede: "Mark these sample frames the way a family would. The counter stops you at the package's pick limit.",
    },
  },

  quotations: {
    slug: "quotations",
    metaTitle: "Quotation maker for wedding photographers",
    metaDescription:
      "Build package quotations from the booking, send numbered versions the family opens from a link, and turn the agreed version into a GST invoice.",
    title: "Quotations that start from the booking, not a blank page.",
    lede: "The quotation maker fills in the couple, the functions and your package. Send a version the family opens from a link, and turn the agreed one into a GST invoice.",
    blocks: [
      {
        today:
          "Quotations are a Word file copied from the last wedding, with last wedding's names still in it.",
        title: "Built from the booking and your packages",
        body: "Add programs with what's included at each function, deliverables, complimentary items and add-ons with their own prices, then one price for the event with a discount in % or ₹. Premade packages fill most of it in.",
        points: [
          "Premade packages for your usual offers",
          "Or upload your own PDF, JPG or PNG quotation",
          "Your payment policy and terms printed in the PDF",
        ],
        visual: { kind: "screen", screen: "quotation" },
      },
      {
        today: "Nobody is sure which version the family agreed to.",
        title: "Versions, so the agreed price is never in doubt",
        body: "Sending a quotation freezes that version. If the booking changes later you see a flag instead of a silent edit, and marking the booking as booked fixes the agreed version.",
        points: [
          "Numbered versions, with a share link that always shows the latest",
          "Booking changes flagged, never applied without you",
          "Autosaves while you work",
        ],
        visual: { kind: "screen", screen: "bookingDetail" },
      },
      {
        today: "The invoice is typed again, and the GST is worked out on a calculator.",
        title: "From the agreed quotation to a GST invoice",
        body: "The agreed lines carry into the invoice. Choose 18, 12 or 5% GST, inclusive, exclusive or none, with your own numbering, then record advances and payments against it.",
        points: [
          "Your own invoice numbering, with revisions",
          "Receipts for every payment",
          "Several business profiles if you bill under more than one name",
        ],
        visual: { kind: "screen", screen: "invoice" },
      },
    ],
    demo: {
      kind: "gst",
      title: "See the GST worked out",
      lede: "Pick a GST rate and whether your price includes it. The sample package total updates the way an invoice would.",
    },
  },

  "event-dates": {
    slug: "event-dates",
    metaTitle: "Wedding function dates, crew and calendar",
    metaDescription:
      "Every function of a wedding with its date, venue and crew. Pencil in tentative dates, leave a date to be decided, and get a warning before you double-book.",
    title: "Every function, every date, and who is shooting it.",
    lede: "One booking holds the haldi, sangeet, wedding and reception, each with its own date, time and venue. Pencil in dates the family hasn't fixed, and see a clash before you say yes.",
    blocks: [
      {
        today: "Dates sit across a diary, a spreadsheet and three WhatsApp chats.",
        title: "Every function in one booking",
        body: "Add as many functions as the family plans, each with its own name, date, time and venue. One or two contact people from the family show on every function, so the crew always knows who to call.",
        points: [
          "Custom function names: Haldi, Mehendi, Sangeet, Phera, anything",
          "Leave a date as “to be decided” until the family confirms",
          "Tick a date as tentative to pencil it in",
        ],
        visual: { kind: "screen", screen: "bookingDetail" },
      },
      {
        today: "A second enquiry for the same date gets accepted before anyone checks.",
        title: "Clash warnings before you say yes",
        body: "Every save checks the dates and the crew against your other bookings. You see the clash and decide: the warning never blocks you, so a big studio can still run two weddings on one day.",
        points: [
          "Query while dates are tentative, Booked once the advance comes in",
          "Tentative dates warn but never hold crew",
          "Marking as booked checks again",
        ],
        visual: { kind: "screen", screen: "calendar" },
      },
      {
        today: "On the day, the schedule lives in someone's head.",
        title: "The season on a calendar, today on your phone",
        body: "The month calendar shows the whole season with tentative dates marked. On the day, open the app on the way to the venue for each function's time, venue, contact people and crew.",
        points: [
          "Crew assigned per function, details shared on WhatsApp",
          "A phone agenda for the day",
          "An order PDF to share with the family",
        ],
        visual: { kind: "screen", screen: "todayPhone" },
      },
    ],
    demo: {
      kind: "clash",
      title: "Try a clash check",
      lede: "Assign a photographer to the wedding day of this sample booking. One of them is already on another wedding that date.",
    },
  },
};

export const FEATURE_ORDER: FeatureSlug[] = ["face-search", "photo-selection", "quotations", "event-dates"];
