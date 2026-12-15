import {
  CardSkeleton,
  LoadingBody,
  SectionHeadingSkeleton,
  TableSkeleton,
} from "@/components/shared/page-skeletons";
import { StatsSkeleton } from "@/components/shared/states";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BillingLoading() {
  return (
    <LoadingBody>
      <StatsSkeleton count={4} />
      <div className="space-y-4">
        <SectionHeadingSkeleton />
        <CardSkeleton lines={4} />
      </div>
      <div className="space-y-4">
        <SectionHeadingSkeleton action />
        <TableSkeleton rows={4} columns={5} />
      </div>
    </LoadingBody>
  );
}
