import {
  CardSkeleton,
  HeaderSkeleton,
  LoadingPage,
  SectionHeadingSkeleton,
  TableSkeleton,
} from "@/components/shared/page-skeletons";
import { RowsSkeleton, StatsSkeleton } from "@/components/shared/states";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function ClientsIdLoading() {
  return (
    <LoadingPage width="detail">
      <HeaderSkeleton back={{ href: "/clients", label: "Clients" }} meta actions={2} />
      <CardSkeleton lines={4} />
      <StatsSkeleton count={4} />
      <div className="space-y-4">
        <SectionHeadingSkeleton action />
        <TableSkeleton rows={3} columns={4} />
      </div>
      <div className="space-y-4">
        <SectionHeadingSkeleton action />
        <RowsSkeleton rows={3} />
      </div>
    </LoadingPage>
  );
}
