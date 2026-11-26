import type { Metadata } from "next";

import { MarketingSection, PageHero } from "@/components/marketing/section";
import { CostPoints } from "@/features/marketing/compare/costs";
import { ComparisonMatrix, OthersStronger } from "@/features/marketing/compare/matrix";
import { StageComparison } from "@/features/marketing/compare/stages";
import { CTA } from "@/features/marketing/site";

export const metadata: Metadata = {
  title: "Why Studio Slate",
  description:
    "How a wedding runs on spreadsheets, WhatsApp groups and Drive links, and how it runs in Studio Slate. A fair comparison with the other kinds of tools studios use.",
  robots: { index: true, follow: true },
};

/**
 * The comparison page: the usual way against one place, stage by stage and tool by tool.
 */
export default function WhyStudioSlatePage() {
  return (
    <>
      <PageHero
        label="Why Studio Slate"
        title="A wedding shouldn't live in six apps."
        lede="A sheet for dates, a WhatsApp group for crew, a PDF for the quotation and a Drive link for the photos. It works until the season gets busy. Studio Slate keeps the whole wedding in one place."
        secondary={CTA.pricing}
      />

      <MarketingSection
        id="stages"
        label="Stage by stage"
        title="One wedding, run two ways"
        lede="Eight stages, from the first enquiry to the guests' photos. On the left, the tools most studios juggle today. On the right, the same stage in Studio Slate."
        pattern="dots"
      >
        <StageComparison />
      </MarketingSection>

      <MarketingSection
        id="compare"
        tone="raised"
        label="Side by side"
        title="Compared with the tools studios use today"
        lede="Guest photo-sharing apps, generic CRMs and spreadsheets each solve part of a wedding. Studio Slate covers the studio's whole job, from booking to delivery."
        pattern="grid"
      >
        <ComparisonMatrix />
        <div className="mt-24 lg:mt-32">
          <OthersStronger />
        </div>
      </MarketingSection>

      <MarketingSection
        id="costs"
        label="Running costs"
        title="Built to keep your running costs low"
        lede="A wedding is thousands of large files. Studio Slate is designed so you don't pay twice to store them or to send them."
        pattern="dots"
      >
        <CostPoints />
      </MarketingSection>
    </>
  );
}
