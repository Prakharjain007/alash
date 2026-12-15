import type { Metadata } from "next";

import { PageHero } from "@/components/marketing/section";
import { FaqExplorer } from "@/features/marketing/faq/faq-explorer";
import { faqGroups } from "@/features/marketing/pricing/faq-content";
import { FaqJsonLd } from "@/features/marketing/pricing/faq-list";
import { PRODUCT_NAME } from "@/lib/brand";

export const metadata: Metadata = {
  title: "FAQ",
  description: `Answers about ${PRODUCT_NAME}: originals in your Google Drive, album selection, Spotlight (guest face search) and privacy, team roles and devices. Billing questions are on the pricing page.`,
  robots: { index: true, follow: true },
};

export default function FaqPage() {
  return (
    <>
      <FaqJsonLd groups={faqGroups()} />
      <PageHero
        label="FAQ"
        title="Questions studios ask us."
        lede="Where your photos live, how the family picks the album, what happens to a guest's selfie and who in your team sees what. Questions about the trial and payments are answered on the pricing page."
        secondary={{ href: "/pricing#billing", label: "Billing questions" }}
      />
      <FaqExplorer />
    </>
  );
}
