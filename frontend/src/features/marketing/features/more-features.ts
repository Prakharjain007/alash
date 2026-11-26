/**
 * Everything Studio Slate does besides the four focus features, listed once on /features as a
 * table. No cards and no pages for these (owner decision 2026-11-17). Each row maps to a Built row
 * in docs/FEATURE_MAP.md.
 */
export type FeatureRow = { name: string; what: string };
export type FeatureGroup = { title: string; rows: FeatureRow[] };

export const MORE_FEATURES: FeatureGroup[] = [
  {
    title: "Bookings and team",
    rows: [
      {
        name: "Query and Booked stages",
        what: "Pencil in a wedding as a Query, mark it Booked when the advance comes in.",
      },
      {
        name: "Crew list",
        what: "Photographers and cinematographers with roles, phones and day rates. No login needed.",
      },
      {
        name: "Team logins",
        what: "Owner, manager, photographer and editor, each seeing only what the role needs.",
      },
      {
        name: "Leads",
        what: "Enquiries from your galleries and portfolio page become a Query in one click.",
      },
      {
        name: "Tasks and reminders",
        what: "Due dates on clients and bookings, with reminders when they come up.",
      },
      { name: "Portfolio page", what: "A public page for your studio with an Enquire button and a QR code." },
      { name: "Season calendar", what: "Every function on a month calendar, with tentative dates marked." },
      { name: "Today on your phone", what: "Today's functions with time, venue, contact people and crew." },
      { name: "Contact people", what: "One or two family contacts shown on every function." },
      { name: "Notifications", what: "One place in the app for every alert, plus email, SMS and WhatsApp." },
      { name: "Referrals", what: "Invite another studio from your portfolio page." },
    ],
  },
  {
    title: "Billing",
    rows: [
      {
        name: "Premade packages",
        what: "Save your packages once; they fill a booking's total and first quotation.",
      },
      { name: "Account book", what: "What each client has paid and still owes, and what each wedding cost." },
      { name: "Billing passcode", what: "Money screens relock after 15 minutes idle, or with one tap." },
      { name: "Excel exports", what: "Clients, selections and gallery views as Excel files." },
      {
        name: "GST invoices",
        what: "18, 12 or 5% GST, inclusive, exclusive or none, with your own numbering and revisions.",
      },
      { name: "Receipts and payments", what: "Record advances and payments with a receipt for each." },
      { name: "Business profiles", what: "Several letterheads if you bill under more than one name." },
      { name: "Order PDF", what: "A summary of the booking to share with the family." },
      {
        name: "Uploaded quotations",
        what: "Prefer your own design? Upload a PDF, JPG or PNG quotation instead.",
      },
    ],
  },
  {
    title: "Uploads and galleries",
    rows: [
      {
        name: "Resumable uploads",
        what: "Upload in the browser into folders per function; dropped connections resume.",
      },
      {
        name: "Originals in your Drive",
        what: "Full-size files go to your own Google Drive; we keep only light web copies.",
      },
      {
        name: "Watermark",
        what: "Your studio name added to gallery photos as they are shown, never stored.",
      },
      { name: "Downloads", what: "Single photos or a ZIP per folder, only when you allow it." },
      { name: "Event insights", what: "Views, downloads, guests and picks for each event." },
      { name: "Gallery themes", what: "Galleries in your studio's style." },
      { name: "Gallery access", what: "A PIN, or the album ID and the shoot date." },
      { name: "Face-only galleries", what: "Set a gallery so each guest sees only the photos they are in." },
      { name: "Import from Drive", what: "Bring existing folders in from your Google Drive." },
      { name: "Selection report", what: "The family's picks as a PDF or Excel file." },
      { name: "Reopen selection", what: "Let the family change their picks after they submit." },
      {
        name: "Remove clean-up",
        what: "Web copies of photos marked Remove are deleted after selection closes.",
      },
    ],
  },
  {
    title: "Guests",
    rows: [
      { name: "QR poster", what: "A poster for the venue, made from the booking." },
      { name: "Guest sign-in", what: "With a WhatsApp code or Google, so you know who looked." },
      { name: "People view", what: "The event's guests grouped by face, in your gallery panel." },
      { name: "WhatsApp delivery", what: "Found photos sent to the guest on WhatsApp." },
      { name: "Save all", what: "Guests download every photo they're in at once, when you allow it." },
      { name: "Enquire button", what: "Guests who loved the photos can enquire with your studio." },
    ],
  },
  {
    title: "Privacy and your data",
    rows: [
      { name: "Audit log", what: "Every studio action is recorded." },
      { name: "Consent screen", what: "Every guest agrees before a selfie is taken." },
      { name: "Forget me", what: "Guests can remove their own details at any time." },
      {
        name: "Automatic deletion",
        what: "Face data and guest details are deleted when the event expires or is deleted.",
      },
      {
        name: "Data export and deletion",
        what: "Export the studio's data, or delete the studio and your account, from Settings.",
      },
      { name: "Hosted in India", what: "Studio and guest data are stored in India." },
    ],
  },
];
