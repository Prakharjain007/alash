import type { Metadata } from "next";
import Link from "next/link";

import { GlassPanel } from "@/components/marketing/glass-panel";
import { MarketingSection, PageHero, ctaSecondary } from "@/components/marketing/section";
import { BillingFaq } from "@/features/marketing/pricing/faq-accordion";
import { PackCards } from "@/features/marketing/pricing/pack-cards";
import { PlanCards } from "@/features/marketing/pricing/plan-cards";
import { PlanCompare } from "@/features/marketing/pricing/plan-compare";
import { CTA } from "@/features/marketing/site";
import { getPlanCatalogue } from "@/lib/api/server";
import { PRODUCT_NAME } from "@/lib/brand";

export const metadata: Metadata = {
  title: "Pricing",
  description: `${PRODUCT_NAME} plans for wedding photography studios: every plan has bookings, GST billing, galleries, album selection and Spotlight, the guest face search. Start with a free trial.`,
  robots: { index: true, follow: true },
};

/** A glass notice for when the plans can't be shown. */
function PlansNotice({ title, body, status }: { title: string; body: string; status?: boolean }) {
  return (
    <GlassPanel role={status ? "status" : undefined} className="mx-auto max-w-2xl p-8 text-center sm:p-10">
      <p className="font-display text-fg text-3xl leading-9 font-semibold">{title}</p>
      <p className="text-fg-soft mx-auto mt-3 max-w-md text-sm leading-6 sm:text-base sm:leading-7">{body}</p>
      <Link href={CTA.talk.href} className={`${ctaSecondary} mt-7`}>
        {CTA.talk.label}
      </Link>
    </GlassPanel>
  );
}

/** Plans, their limits, face-search packs and billing answers (features are listed on /features, not here). Every price comes from GET /api/v1/plans. */
export default async function PricingPage() {
  const catalogue = await getPlanCatalogue();
  const trialDays = catalogue?.trial_days ?? null;
  const plans = catalogue?.plans ?? [];
  const packs = catalogue?.packs ?? [];

  return (
    <>
      <PageHero
        label="Pricing"
        title="Every feature on every plan."
        lede={`Plans differ only in how many weddings are live at once, how many guest face-search events are included and how long galleries stay up. ${
          trialDays
            ? `Start with a ${trialDays}-day free trial; nothing is charged before it ends.`
            : "Start with a free trial."
        }`}
        secondary={
          plans.length > 1
            ? { href: "#compare", label: "Compare plans" }
            : { href: "#billing", label: "How billing works" }
        }
      />

      <section
        id="plans"
        aria-labelledby="plans-title"
        className="relative isolate scroll-mt-24 overflow-x-clip py-20 lg:py-28"
      >
        <div className="max-w-page mx-auto px-4 sm:px-6 lg:px-10">
          <h2 id="plans-title" className="sr-only">
            Plans
          </h2>
          {catalogue === null ? (
            <PlansNotice
              status
              title="Prices didn't load"
              body="We couldn't reach the price list just now. Refresh the page in a minute, or ask us and we'll send you the plans."
            />
          ) : plans.length === 0 ? (
            <PlansNotice
              title="Plans are being finalised"
              body="You can start the free trial today. Ask us for launch pricing."
            />
          ) : (
            <PlanCards plans={plans} trialDays={catalogue.trial_days} />
          )}
          <p className="text-fg-muted mt-14 text-center text-sm">
            Prices are in Indian rupees. GST at 18% is added to every payment and shown on your invoice.
          </p>
        </div>
      </section>

      {plans.length > 1 ? (
        <MarketingSection
          id="compare"
          tone="raised"
          width="detail"
          label="Compare"
          title="The plans side by side."
          lede="The same studio app on every plan. Only these limits change."
        >
          <PlanCompare plans={plans} />
        </MarketingSection>
      ) : null}

      {packs.length > 0 ? (
        <MarketingSection
          id="packs"
          tone="raised"
          label="Face-search packs"
          title="More guest face-search events."
          lede="Spotlight is switched on per wedding, and each wedding that uses it is one event. When you use up the events in your plan, add a pack."
        >
          <PackCards packs={packs} />
        </MarketingSection>
      ) : null}

      <MarketingSection
        id="billing"
        width="form"
        label="Billing"
        title="How billing works."
        lede={
          <>
            Straight answers about the trial, payments and invoices. More in the{" "}
            <Link href="/faq" className="text-fg hover:text-accent underline underline-offset-4">
              full FAQ
            </Link>
            .
          </>
        }
      >
        <BillingFaq trialDays={trialDays} />
      </MarketingSection>
    </>
  );
}
