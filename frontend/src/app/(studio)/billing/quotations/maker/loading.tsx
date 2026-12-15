import { FormSkeleton, HeaderSkeleton, LoadingPage } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BillingQuotationsMakerLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        title="Quotation maker"
        description="Prepare a standalone estimate and save it as a PDF."
        actions={1}
      />
      <FormSkeleton sections={[3, 4, 2]} />
    </LoadingPage>
  );
}
