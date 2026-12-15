import { LoadingBody, SectionHeadingSkeleton, TableSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BillingQuotationsLoading() {
  return (
    <LoadingBody>
      <div className="space-y-4">
        <SectionHeadingSkeleton action />
        <TableSkeleton rows={5} columns={4} />
      </div>
    </LoadingBody>
  );
}
