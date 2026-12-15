import { HeaderSkeleton, LoadingPage, TabsSkeleton } from "@/components/shared/page-skeletons";
import { RowsSkeleton } from "@/components/shared/states";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function TasksLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        title="Tasks"
        description="Follow-ups for clients and bookings. Due reminders arrive in the bell."
        actions={1}
      />
      <TabsSkeleton variant="pill" count={2} />
      <RowsSkeleton rows={6} />
    </LoadingPage>
  );
}
