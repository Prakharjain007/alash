import Link from "next/link";
import { PageContainer, PageHeader } from "@/components/layout/page";
import { getMe } from "@/lib/api/server";
import { QuoteMaker } from "@/features/makers/quote-maker";

export default async function QuotationMakerPage() {
  const studio = (await getMe())?.active_studio;
  return (
    <PageContainer>
      <PageHeader
        title="Quotation maker"
        description="Prepare a standalone estimate and save it as a PDF."
        actions={<Link href="/billing/quotations">Back to quotations</Link>}
      />
      <QuoteMaker key={studio?.id} draftId={studio?.id} />
    </PageContainer>
  );
}
