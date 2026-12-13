import { PageContainer, PageHeader } from "@/components/layout/page";
import { QuoteMaker } from "@/features/makers/quote-maker";

export const metadata = { title: "Wedding quotation maker" };

export default function WeddingQuotationMakerPage() {
  return (
    <PageContainer className="mx-auto px-4 pt-24 sm:px-6">
      <PageHeader
        title="Wedding quotation maker"
        description="Price each service, choose a design and save your estimate as a PDF."
      />
      <QuoteMaker />
    </PageContainer>
  );
}
