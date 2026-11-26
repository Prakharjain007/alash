import {
  BriefcaseBusiness,
  CalendarCheck2,
  Camera,
  Clock,
  Crown,
  HardDrive,
  Inbox,
  MapPin,
  ReceiptIndianRupee,
  Users,
} from "lucide-react";
import type { Metadata } from "next";

import { BrowserFrame, PhoneFrame } from "@/components/marketing/frames";
import { MarketingSection, PageHero } from "@/components/marketing/section";
import { AudienceRow, BenefitTile } from "@/features/marketing/audiences/parts";
import { CTA } from "@/features/marketing/site";

export const metadata: Metadata = {
  title: "For studios and photographers",
  description:
    "What Studio Slate gives a wedding photography studio: the season and the money for owners, bookings and quotations for managers, today's functions for photographers, and no logins for freelance crew.",
  robots: { index: true, follow: true },
};

const ROLES = [
  {
    icon: Crown,
    who: "Owners",
    title: "The season and the money, at a glance",
    body: "See every booking, what each client has paid and still owes, and what each wedding cost. Billing sits behind its own passcode.",
    points: [
      "An account book for every client",
      "Expenses per wedding, crew included",
      "Every change written to an audit log",
    ],
    visual: <BrowserFrame screen="clients" />,
  },
  {
    icon: BriefcaseBusiness,
    who: "Managers",
    title: "Bookings and quotations without the back-and-forth",
    body: "Take an enquiry to a booked wedding: functions, dates and venues, a quotation from your packages, and a GST invoice from the agreed version.",
    points: [
      "Leads from your galleries and portfolio page",
      "Clash warnings on every save",
      "Quotation versions the family opens from a link",
    ],
    visual: <BrowserFrame screen="bookings" />,
  },
  {
    icon: Camera,
    who: "Photographers and editors",
    title: "Only the functions you're on",
    body: "Open the app on the way to the venue: today's functions with time, venue, the family's contact people and who else is shooting.",
    points: [
      "A phone agenda for the day",
      "No money screens for these roles",
      "Upload into folders per function",
    ],
    visual: <PhoneFrame screen="todayPhone" />,
    narrow: true,
  },
  {
    icon: Users,
    who: "Freelance crew",
    title: "No app, no login, just the details",
    body: "Keep freelancers in a crew list with their role, phone and day rate. Assign them to functions and send each one the details on WhatsApp.",
    points: [
      "Day rates beside each name for costing",
      "Warned when someone is booked twice",
      "Details sent in one message",
    ],
    visual: <BrowserFrame screen="crew" />,
  },
];

export default function ForStudiosPage() {
  return (
    <>
      <PageHero
        label="For studios and photographers"
        title="Spend the season shooting, not chasing."
        lede="Studio Slate gives each person in your studio the part of the wedding they need, and keeps the rest out of their way."
        secondary={CTA.pricing}
      />

      <div className="max-w-page mx-auto space-y-20 px-4 py-24 sm:px-6 lg:space-y-24 lg:px-10 lg:py-28">
        {ROLES.map((r, i) => (
          <AudienceRow
            key={r.who}
            index={i}
            icon={r.icon}
            who={r.who}
            title={r.title}
            body={r.body}
            points={r.points}
            visual={r.visual}
            narrowVisual={r.narrow}
          />
        ))}
      </div>

      <MarketingSection
        id="business"
        tone="raised"
        title="What changes for the business"
        lede="Less time on admin in the busiest months, and fewer things that slip."
      >
        <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <BenefitTile
            icon={CalendarCheck2}
            tone="warning"
            title="Fewer double bookings"
            body="Date and crew clashes show up before you confirm, not on the wedding morning."
          />
          <BenefitTile
            icon={Clock}
            tone="info"
            title="Quotes out the same day"
            body="Packages and the booking fill the quotation, so a quote takes minutes, not an evening."
          />
          <BenefitTile
            icon={ReceiptIndianRupee}
            tone="success"
            title="Balances you can see"
            body="Every client's paid and due amounts in one account book, with receipts."
          />
          <BenefitTile
            icon={Inbox}
            tone="accent"
            title="Enquiries from every gallery"
            body="Guests who find their photos can enquire with your studio from the same page."
          />
        </ul>
      </MarketingSection>

      <MarketingSection
        id="your-data"
        title="Your photos and data stay yours"
        lede="Full-size originals go to your studio's own Google Drive, in folders per wedding and function. You can export the studio's data or delete it from Settings."
      >
        <ul className="grid gap-5 sm:grid-cols-3">
          <BenefitTile
            icon={HardDrive}
            tone="accent"
            title="Originals in your Drive"
            body="We keep only the light copies the gallery needs."
          />
          <BenefitTile
            icon={Users}
            tone="accent"
            title="Your whole team"
            body="Owner, manager, photographer and editor logins, each with the right access."
          />
          <BenefitTile
            icon={MapPin}
            tone="accent"
            title="Hosted in India"
            body="Studio and guest data are stored in India."
          />
        </ul>
      </MarketingSection>
    </>
  );
}
