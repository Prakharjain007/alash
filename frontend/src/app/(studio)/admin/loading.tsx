import { HeaderSkeleton, LoadingPage, TableSkeleton } from "@/components/shared/page-skeletons";
import { StatsSkeleton } from "@/components/shared/states";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function AdminLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton actions={1} />
      <StatsSkeleton count={4} />
      <TableSkeleton rows={6} columns={5} />
    </LoadingPage>
  );
}
