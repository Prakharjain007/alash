import type { Metadata } from "next";
import Link from "next/link";

import { LegalDoc, LegalList, LegalSection } from "@/components/layout/legal";
import { PRODUCT_NAME } from "@/lib/brand";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Privacy policy" };

export default function PrivacyPage() {
  return (
    <LegalDoc
      title="Privacy policy"
      intro={
        <>
          How {LEGAL.entity} handles personal data in {PRODUCT_NAME}, for studios, their clients and the
          guests who find their photos. Written to meet the Digital Personal Data Protection Act, 2023 and the
          Information Technology Act, 2000.
        </>
      }
    >
      <LegalSection title="Who is responsible">
        <LegalList
          items={[
            <>
              <strong className="text-ink font-medium">Studio accounts:</strong> for the details of studio
              owners and their team, we decide how the data is used and are the Data Fiduciary.
            </>,
            <>
              <strong className="text-ink font-medium">Clients and guests:</strong> for the people a studio
              photographs and the guests who use its galleries, the studio is the Data Fiduciary. We process
              that data for the studio, only to run the service. Questions about it can go to the studio or to
              us.
            </>,
          ]}
        />
      </LegalSection>

      <LegalSection title="What we collect">
        <LegalList
          items={[
            "Studio accounts: name, email, phone number, password (stored only as a secure hash), studio name, logo, billing and GST details, and team members’ names and roles.",
            "What studios add: clients’ names and contact details, wedding and function details, crew details, quotations, invoices, payments recorded, and photos.",
            "Gallery visitors and guests: the name and phone number or Google account you sign in with, your photo picks and comments, and the list of photos you appear in.",
            "Faceprints: a numeric description of each face the system detects in a studio’s event photos, used to match guests within that event.",
            "Technical data: sign-in sessions, IP address, device and browser type, and security logs, used to keep accounts safe.",
          ]}
        />
      </LegalSection>

      <LegalSection title="Selfies and face data">
        <p>Face matching is only used after a guest sees a consent screen and agrees.</p>
        <LegalList
          items={[
            "The blink-and-turn liveness check runs on the guest’s own phone.",
            "The selfie is sent to our server only to make a faceprint, matched against that one event, and deleted as soon as the search finishes. It is never stored.",
            "Searches never look across events or studios.",
            "Faceprints from event photos, and guests’ names, numbers and photo lists, are deleted automatically when the gallery expires or the studio deletes the event.",
            "A guest can delete everything about them at any time with “Forget me” on their photos page.",
          ]}
        />
      </LegalSection>

      <LegalSection title="Why we use it">
        <LegalList
          items={[
            "to run the service: bookings, billing, galleries, photo selection and delivery;",
            "to send the messages the service needs, such as sign-in codes, gallery links, selection reminders and receipts, by email, SMS or WhatsApp;",
            "to keep the service secure, prevent abuse and fix problems;",
            "to meet legal duties, such as tax records.",
          ]}
        />
        <p>
          We do not sell personal data, show advertising, or use clients’ or guests’ photos or face data to
          train AI models.
        </p>
      </LegalSection>

      <LegalSection title="Who we share it with">
        <p>Only the service providers we need to run the service, each bound to protect the data:</p>
        <LegalList
          items={[
            "Amazon Web Services (Mumbai) for servers and the database;",
            "Cloudflare for web-sized photo copies, delivery and security;",
            "Google, for sign-in with Google and for storing originals in the studio’s own Google Drive;",
            "Razorpay for payments;",
            "Resend (email), MSG91 (SMS) and Meta’s WhatsApp Business Platform for messages.",
          ]}
        />
        <p>
          We may also share data when the law requires it, for example on a valid order from a court or
          authority.
        </p>
      </LegalSection>

      <LegalSection title="Where it is stored and for how long">
        <p>
          Data is stored in India where our providers allow it, mainly in AWS Mumbai. Some providers may
          process data outside India under the safeguards the law requires.
        </p>
        <LegalList
          items={[
            "Selfies: deleted right after matching.",
            "Faceprints and guest data: until the gallery expires or the event is deleted.",
            "Web-sized photo copies: until the gallery expires or the studio deletes them. Originals stay in the studio’s Google Drive.",
            "Studio account data: while the account is open, then deleted within a reasonable time, except invoices and records we must keep by law.",
          ]}
        />
      </LegalSection>

      <LegalSection title="Your rights">
        <p>Under the DPDP Act you can ask to:</p>
        <LegalList
          items={[
            "see a summary of the personal data held about you and how it is used;",
            "correct or update it;",
            "delete it, or withdraw your consent (this stops face matching for you straight away);",
            "name someone to act for you if you die or become unable to;",
            "complain to us, and then to the Data Protection Board of India if you are not satisfied.",
          ]}
        />
        <p>
          Studio owners can export or delete their data from Settings. Clients and guests can contact the
          studio, or write to us and we will help.
        </p>
      </LegalSection>

      <LegalSection title="Children">
        <p>
          Studio accounts are for adults. A guest under 18 should use face matching only with a parent’s or
          guardian’s consent.
        </p>
      </LegalSection>

      <LegalSection title="Security">
        <p>
          Data is encrypted in transit and at rest, photos are served only through short-lived signed links,
          passwords are stored as secure hashes, and access inside a studio is limited by role. No system is
          perfectly secure; if a breach affects you, we will tell you and the Data Protection Board as the law
          requires.
        </p>
      </LegalSection>

      <LegalSection title="Cookies">
        <p>
          We use only the cookies needed to keep you signed in and protect forms. We do not use advertising or
          tracking cookies.
        </p>
      </LegalSection>

      <LegalSection title="Grievance Officer">
        <p>
          {LEGAL.grievanceOfficer}, {LEGAL.grievanceEmail}, {LEGAL.address}. We acknowledge complaints within
          24 hours and resolve them within 15 days. More ways to reach us are on the{" "}
          <Link href="/contact" className="text-ink underline underline-offset-4">
            contact page
          </Link>
          .
        </p>
      </LegalSection>

      <LegalSection title="Changes to this policy">
        <p>
          If we change this policy in a way that matters, we will tell studios by email or in the app before
          it applies, and update the date at the top.
        </p>
      </LegalSection>
    </LegalDoc>
  );
}
