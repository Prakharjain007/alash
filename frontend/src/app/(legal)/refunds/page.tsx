import type { Metadata } from "next";
import Link from "next/link";

import { LegalDoc, LegalList, LegalSection } from "@/components/layout/legal";
import { PRODUCT_NAME } from "@/lib/brand";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Refund and cancellation policy" };

export default function RefundsPage() {
  return (
    <LegalDoc
      title="Refund and cancellation policy"
      intro={<>How cancelling and refunds work for {PRODUCT_NAME} plans and add-ons.</>}
    >
      <LegalSection title="Cancelling a plan">
        <LegalList
          items={[
            <>
              You can cancel at any time by emailing {LEGAL.supportEmail}. Your plan stays active until the
              end of the period you have paid for and then does not renew.
            </>,
            "After that, your account moves to the free plan’s limits. Nothing in your Google Drive is touched, and you can export your data before or after cancelling.",
          ]}
        />
      </LegalSection>

      <LegalSection title="Refunds">
        <LegalList
          items={[
            "If you were charged by mistake, charged twice, or charged after cancelling, we refund the full amount.",
            "If the service was unavailable for a long time because of a fault on our side, write to us and we will refund or credit the affected period.",
            "Otherwise, payments for a period that has started are not refunded, and unused AI event packs or add-ons are not refundable once used.",
          ]}
        />
      </LegalSection>

      <LegalSection title="How refunds are paid">
        <p>
          Approved refunds go back to the original payment method through Razorpay within 5–7 working days.
          Your bank may take a few more days to show it.
        </p>
      </LegalSection>

      <LegalSection title="Payments between studios and their clients">
        <p>
          Advances, instalments and other payments a client makes to a studio are between the client and the
          studio, under the studio’s own terms. {LEGAL.entity} does not hold or refund that money.
        </p>
      </LegalSection>

      <LegalSection title="Shipping">
        <p>
          {PRODUCT_NAME} is an online service. Nothing is shipped; access starts as soon as payment succeeds.
        </p>
      </LegalSection>

      <LegalSection title="Ask for a refund">
        <p>
          Email {LEGAL.supportEmail} with your studio name and payment details within 30 days of the charge.
          We reply within 2 working days. See the{" "}
          <Link href="/contact" className="text-ink underline underline-offset-4">
            contact page
          </Link>{" "}
          for other ways to reach us.
        </p>
      </LegalSection>
    </LegalDoc>
  );
}
