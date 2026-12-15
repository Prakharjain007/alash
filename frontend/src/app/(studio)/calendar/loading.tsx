import { CalendarSkeleton, HeaderSkeleton, LoadingPage } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function CalendarLoading() {
  return (
    <LoadingPage className="space-y-4">
      <HeaderSkeleton title="Calendar" actions={1} />
      <CalendarSkeleton />
    </LoadingPage>
  );
}
