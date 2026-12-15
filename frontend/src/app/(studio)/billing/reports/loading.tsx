import { LoadingBody, TableSkeleton, TabsSkeleton } from "@/components/shared/page-skeletons";
import { StatsSkeleton } from "@/components/shared/states";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BillingReportsLoading() {
  return (
    <LoadingBody>
      <TabsSkeleton variant="pill" count={5} />
      <StatsSkeleton count={3} />
      <TableSkeleton rows={6} columns={5} />
    </LoadingBody>
  );
}
