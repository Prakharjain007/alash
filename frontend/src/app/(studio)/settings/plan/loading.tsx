import {
  HeaderSkeleton,
  LoadingBody,
  PanelSectionSkeleton,
  SectionHeadingSkeleton,
  TableSkeleton,
} from "@/components/shared/page-skeletons";
import { StatsSkeleton } from "@/components/shared/states";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsPlanLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Plan and AI credits"
        description="Your plan sets how many galleries you can run and how long they stay live. AI credits turn on Spotlight for one event each."
      />
      <StatsSkeleton count={3} />
      <PanelSectionSkeleton fields={2} />
      <div className="space-y-4">
        <SectionHeadingSkeleton description={false} />
        <TableSkeleton rows={3} columns={4} />
      </div>
    </LoadingBody>
  );
}
