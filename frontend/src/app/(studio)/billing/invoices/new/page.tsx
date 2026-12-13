"use client";

import Link from "next/link";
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
        description="Choose who to bill, add what you’re charging for, then preview the invoice before saving."
        actions={
          <>
            <Link
              href="/settings/billing#invoice-design"
              target="_blank"
              rel="noreferrer"
              className="text-sm font-medium underline underline-offset-4"
            >
              Invoice design <span className="sr-only">(opens in a new tab)</span>
            </Link>
            <LockBillingButton />
          </>
        }
      />
      <LetterheadAsk what="invoice" />
      <Suspense>
        <NewInvoice />
      </Suspense>
    </PageContainer>
  );
}
