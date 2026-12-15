import {
  HeaderSkeleton,
  LoadingBody,
  PanelSectionSkeleton,
  SectionHeadingSkeleton,
  TableSkeleton,
} from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsAvailabilityLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Availability"
        description="Tell the booking calendar how much work you take. Full and closed days show when you pick a date, and only warn: you can still book them."
      />
      <PanelSectionSkeleton fields={2} />
      <PanelSectionSkeleton rows={3} />
      <div className="space-y-4">
        <SectionHeadingSkeleton action />
        <TableSkeleton rows={3} columns={3} />
      </div>
    </LoadingBody>
  );
}
