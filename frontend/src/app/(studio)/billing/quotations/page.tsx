"use client";

import { Section } from "@/components/layout/page";
import { QuotationList } from "@/features/billing/quotation-list";

export default function QuotationsPage() {
  return (
    <Section>
      <QuotationList readOnly />
    </Section>
  );
}
