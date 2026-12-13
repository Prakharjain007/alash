import Link from "next/link";
import { PageContainer, PageHeader } from "@/components/layout/page";
import { QuoteMaker } from "@/features/makers/quote-maker";

export default function QuotationMakerPage() {
  return (
    <PageContainer>
      <PageHeader
        title="Quotation maker"
        description="Prepare a standalone estimate and save it as a PDF."
        actions={<Link href="/billing/quotations">Back to quotations</Link>}
      />
      <QuoteMaker />
    </PageContainer>
  );
}
