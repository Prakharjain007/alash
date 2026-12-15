import { LoadingBody, SectionHeadingSkeleton, TableSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BillingExpensesLoading() {
  return (
    <LoadingBody>
      <div className="space-y-4">
        <SectionHeadingSkeleton />
        <TableSkeleton rows={6} columns={5} />
      </div>
    </LoadingBody>
  );
}
