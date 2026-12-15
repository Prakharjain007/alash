import {
  HeaderSkeleton,
  LoadingPage,
  SectionHeadingSkeleton,
  TableSkeleton,
} from "@/components/shared/page-skeletons";
import { StatsSkeleton } from "@/components/shared/states";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BillingInvoicesIdLoading() {
  return (
    <LoadingPage width="detail">
      <HeaderSkeleton back={{ href: "/billing/invoices", label: "Invoices" }} meta actions={3} />
      <StatsSkeleton count={4} />
      <div className="space-y-4">
        <SectionHeadingSkeleton band description={false} />
        <TableSkeleton rows={4} columns={4} />
      </div>
      <div className="space-y-4">
        <SectionHeadingSkeleton action description={false} />
        <TableSkeleton rows={2} columns={4} />
      </div>
    </LoadingPage>
  );
}
