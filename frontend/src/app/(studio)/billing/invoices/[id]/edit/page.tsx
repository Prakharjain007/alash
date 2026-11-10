"use client";

import { use } from "react";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { useInvoice } from "@/features/billing/api";
import { LockBillingButton } from "@/features/billing/billing-gate";
import { InvoiceForm } from "@/features/billing/invoice-form";

export default function EditInvoicePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const invoice = useInvoice(id);
  return (
    <PageContainer width="detail">
      {invoice.isPending ? <RowsSkeleton rows={6} /> : null}
      {invoice.isError ? <ErrorState error={invoice.error} onRetry={() => invoice.refetch()} /> : null}
      {invoice.data ? (
        <>
          <PageHeader
            back={{ href: `/billing/invoices/${id}`, label: invoice.data.number }}
            title={`Revise ${invoice.data.number}`}
            description="The number stays the same. The current version is kept in the invoice's history."
            actions={<LockBillingButton />}
          />
          <InvoiceForm invoice={invoice.data} />
        </>
      ) : null}
    </PageContainer>
  );
}
