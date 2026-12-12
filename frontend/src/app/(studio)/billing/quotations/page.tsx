"use client";

import Link from "next/link";
import { Section } from "@/components/layout/page";
import { buttonVariants } from "@/components/ui/button";
import { QuotationList } from "@/features/billing/quotation-list";

export default function QuotationsPage() {
  return (
    <Section>
      <Link href="/billing/quotations/maker" className={buttonVariants({ variant: "outline" })}>
        Open quotation maker
      </Link>
      <QuotationList readOnly />
    </Section>
  );
}
