import type { Metadata } from "next";
import Link from "next/link";

import { LegalDoc, LegalSection } from "@/components/layout/legal";
import { PRODUCT_NAME } from "@/lib/brand";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Contact us" };

export default function ContactPage() {
  return (
    <LegalDoc title="Contact us" intro={<>How to reach the team behind {PRODUCT_NAME}.</>}>
      <LegalSection title="Help with your account">
        <p>
          Email {LEGAL.supportEmail}. We reply within 2 working days, Monday to Saturday. Include your studio
          name so we can find your account quickly.
        </p>
      </LegalSection>

      <LegalSection title="Guests and clients">
        <p>
          For questions about a gallery, your photos or your selection, contact the studio that shared the
          link with you first; they manage that gallery. To delete your face data and details from a gallery,
          use “Forget me” on your photos page, or write to us.
        </p>
      </LegalSection>

      <LegalSection title="Privacy and grievances">
        <p>
          Grievance Officer: {LEGAL.grievanceOfficer}, {LEGAL.grievanceEmail}. We acknowledge complaints
          within 24 hours and resolve them within 15 days. See the{" "}
          <Link href="/privacy" className="text-ink underline underline-offset-4">
            privacy policy
          </Link>{" "}
          for your rights.
        </p>
      </LegalSection>

      <LegalSection title="Registered office">
        <p>
          {LEGAL.entity}
          <br />
          {LEGAL.address}
        </p>
      </LegalSection>
    </LegalDoc>
  );
}
