import {
  HeaderSkeleton,
  LoadingPage,
  RecordCardsSkeleton,
  TabsSkeleton,
  ToolbarSkeleton,
} from "@/components/shared/page-skeletons";
import { StatsSkeleton } from "@/components/shared/states";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function ClientsLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        title="Clients"
        description="Families you shoot for, with their bookings, tasks and account book."
        actions={2}
      />
      <StatsSkeleton count={4} />
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <TabsSkeleton variant="pill" count={3} />
          <ToolbarSkeleton filters={1} />
        </div>
        <RecordCardsSkeleton count={6} />
      </div>
    </LoadingPage>
  );
}
