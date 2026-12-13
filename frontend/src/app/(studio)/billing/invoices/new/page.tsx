"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { LockBillingButton } from "@/features/billing/billing-gate";
import { InvoiceForm } from "@/features/billing/invoice-form";
import { LetterheadAsk } from "@/features/billing/letterhead-banner";

function NewInvoice() {
  const params = useSearchParams();
  return (
    <InvoiceForm
      defaults={{
        clientId: params.get("client") ?? undefined,
        orderId: params.get("order") ?? undefined,
        quotationId: params.get("quotation") ?? undefined,
      }}
    />
  );
}

export default function NewInvoicePage() {
  return (
    <PageContainer width="detail">
      <PageHeader
        back={{ href: "/billing/invoices", label: "Invoices" }}
        title="New invoice"
        description="The number is assigned from the letterhead's sequence when you save."
        actions={<LockBillingButton />}
      />
      <LetterheadAsk what="invoice" />
      <Suspense>
        <NewInvoice />
      </Suspense>
    </PageContainer>
  );
}
