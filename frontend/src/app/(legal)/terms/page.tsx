import type { Metadata } from "next";
import Link from "next/link";

import { LegalDoc, LegalList, LegalSection } from "@/components/layout/legal";
import { PRODUCT_NAME } from "@/lib/brand";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Terms of service" };

export default function TermsPage() {
  return (
    <LegalDoc
      title="Terms of service"
      intro={
        <>
          These terms are an agreement between {LEGAL.entity} (“we”) and the photography studio or person that
          uses {PRODUCT_NAME} (“you”). By creating an account or using the service, you accept them.
        </>
      }
    >
      <LegalSection title="The service">
        <p>
          {PRODUCT_NAME} helps wedding and event photography studios manage bookings, crew, quotations,
          invoices, client photo selection and photo delivery to guests, including finding a guest’s photos
          from a selfie. Features, plans and limits are described in the app and may change over time. We will
          tell you before a change that takes away something you pay for.
        </p>
      </LegalSection>

      <LegalSection title="Your account">
        <LegalList
          items={[
            "You must be at least 18 and able to enter a contract under Indian law.",
            "Give accurate details and keep your password and sign-in methods safe. You are responsible for what happens under your account and your team members’ accounts.",
            "The studio owner decides who joins the team and what each person can see and do.",
            "Tell us straight away if you think someone has used your account without permission.",
          ]}
        />
      </LegalSection>

      <LegalSection title="Your content and your clients’ data">
        <p>
          Photos, client details, quotations, invoices and everything else you add stay yours. You give us
          permission to store, copy, resize, watermark and show that content only as needed to run the service
          for you. Original files are kept in your own Google Drive; we keep web-sized copies for galleries.
        </p>
        <p>
          For your clients’ and guests’ personal data, you are the Data Fiduciary under the Digital Personal
          Data Protection Act, 2023, and we process it on your instructions. You confirm that you have the
          right to upload the photos and data you add, and that you will tell your clients how you use{" "}
          {PRODUCT_NAME}. Our{" "}
          <Link href="/privacy" className="text-ink underline underline-offset-4">
            privacy policy
          </Link>{" "}
          explains how we handle it.
        </p>
      </LegalSection>

      <LegalSection title="Face matching">
        <p>
          Guests only use face matching after they see a consent screen and agree. Their selfie is deleted as
          soon as the search finishes. Face data from your event photos is used only to match guests within
          that one event and is deleted when the gallery expires or is deleted. You must not use face matching
          to identify or track people outside an event you photographed.
        </p>
      </LegalSection>

      <LegalSection title="Acceptable use">
        <p>You agree not to:</p>
        <LegalList
          items={[
            "upload content you have no right to share, or that is unlawful, obscene or harmful;",
            "send spam or messages people did not agree to receive through the service;",
            "try to break into, overload, copy or reverse engineer the service, or get around its limits;",
            "resell or share access to the service outside your studio team.",
          ]}
        />
        <p>We may suspend accounts that break these rules, and will tell you why unless the law stops us.</p>
      </LegalSection>

      <LegalSection title="Plans, payment and taxes">
        <p>
          Paid plans are billed in advance through our payment partner, Razorpay. Prices are shown before you
          pay and include or add GST as stated at checkout. Plans renew until you cancel. Refunds are covered
          by our{" "}
          <Link href="/refunds" className="text-ink underline underline-offset-4">
            refund and cancellation policy
          </Link>
          . If a payment fails, we may limit your account until it is paid; your data is not deleted because
          of a late payment without notice.
        </p>
      </LegalSection>

      <LegalSection title="Third-party services">
        <p>
          Some features depend on other services, such as Google Drive, WhatsApp, email and SMS providers and
          Razorpay. Their own terms apply to your use of them, and we are not responsible for their outages or
          limits (for example, Google Drive’s daily upload limit).
        </p>
      </LegalSection>

      <LegalSection title="Ending your account">
        <p>
          You can export your data and delete your studio or account at any time from Settings. We may close
          an account that breaks these terms or stays unpaid, after giving notice where we can. When an
          account is closed, we delete its data from our systems within a reasonable time, except where the
          law requires us to keep records (such as invoices). Originals in your Google Drive are not touched.
        </p>
      </LegalSection>

      <LegalSection title="Availability and liability">
        <p>
          We work to keep the service running and your data safe, with regular backups, but we cannot promise
          it will never be interrupted. Keep your originals in Drive and export what matters to you. To the
          extent the law allows, the service is provided “as is”, we are not liable for indirect or
          consequential losses, and our total liability for any claim is limited to the fees you paid us in
          the 12 months before it.
        </p>
      </LegalSection>

      <LegalSection title="Changes to these terms">
        <p>
          We may update these terms. If a change is significant, we will tell you by email or in the app at
          least 15 days before it applies. Using the service after that date means you accept the new terms.
        </p>
      </LegalSection>

      <LegalSection title="Law and disputes">
        <p>
          These terms are governed by the laws of India. Courts in {LEGAL.jurisdiction} have jurisdiction over
          any dispute. Before going to court, please write to us so we can try to sort it out.
        </p>
      </LegalSection>

      <LegalSection title="Contact">
        <p>
          Questions about these terms: {LEGAL.supportEmail}, or see our{" "}
          <Link href="/contact" className="text-ink underline underline-offset-4">
            contact page
          </Link>
          .
        </p>
      </LegalSection>
    </LegalDoc>
  );
}
