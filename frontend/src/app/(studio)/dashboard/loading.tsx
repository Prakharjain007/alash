import {
  CardSkeleton,
  HeaderSkeleton,
  LoadingPage,
  SectionHeadingSkeleton,
} from "@/components/shared/page-skeletons";
import { RowsSkeleton, StatsSkeleton } from "@/components/shared/states";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function DashboardLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        eyebrow
        title="Dashboard"
        description="How the studio is doing: this week's shoots, money to collect and what needs you."
        actions={2}
      />
      <CardSkeleton lines={2} className="bg-hero" />
      <StatsSkeleton />
      <div className="gap-section grid lg:grid-cols-2">
        <div className="space-y-4">
          <SectionHeadingSkeleton action />
          <RowsSkeleton rows={4} />
        </div>
        <div className="space-y-4">
          <SectionHeadingSkeleton />
          <RowsSkeleton rows={4} />
        </div>
      </div>
      <CardSkeleton lines={6} className="hidden sm:block" />
    </LoadingPage>
  );
}
