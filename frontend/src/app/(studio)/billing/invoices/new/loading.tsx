import { FormSkeleton, HeaderSkeleton, LoadingPage, TableSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BillingInvoicesNewLoading() {
  return (
    <LoadingPage width="detail">
      <HeaderSkeleton
        back={{ href: "/billing/invoices", label: "Invoices" }}
        title="New invoice"
        description="The number is assigned from the letterhead's sequence when you save."
        actions={1}
      />
      <FormSkeleton sections={[3, 2]} submit={false} />
      <TableSkeleton rows={3} columns={4} />
    </LoadingPage>
  );
}
