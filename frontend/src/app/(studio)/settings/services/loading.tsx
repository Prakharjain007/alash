import {
  HeaderSkeleton,
  LoadingBody,
  SectionHeadingSkeleton,
  TableSkeleton,
} from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsServicesLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Price list"
        description="What each service, deliverable and add-on costs you and what you usually charge. The quotation maker shows your margin from it, and suggests these names."
        actions={1}
      />
      <div className="space-y-4">
        <SectionHeadingSkeleton action />
        <TableSkeleton rows={5} columns={4} />
      </div>
    </LoadingBody>
  );
}
