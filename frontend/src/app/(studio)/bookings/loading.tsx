import {
  HeaderSkeleton,
  LoadingPage,
  RecordCardsSkeleton,
  StripStatsSkeleton,
  ToolbarSkeleton,
} from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BookingsLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        title="Bookings"
        description="Every wedding and event, with its dates and status."
        actions={2}
      />
      <div className="space-y-4">
        <ToolbarSkeleton filters={2} />
        <StripStatsSkeleton count={4} />
        <RecordCardsSkeleton count={6} />
      </div>
    </LoadingPage>
  );
}
