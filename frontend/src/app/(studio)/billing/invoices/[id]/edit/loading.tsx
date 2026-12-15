import { FormSkeleton, HeaderSkeleton, LoadingPage, TableSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BillingInvoicesIdEditLoading() {
  return (
    <LoadingPage width="detail">
      <HeaderSkeleton description="The number stays the same. The current version is kept in the invoice's history." />
      <FormSkeleton sections={[3, 2]} submit={false} />
      <TableSkeleton rows={3} columns={4} />
    </LoadingPage>
  );
}
