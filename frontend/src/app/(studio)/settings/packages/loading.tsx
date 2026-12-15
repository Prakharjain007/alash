import {
  HeaderSkeleton,
  LoadingBody,
  SectionHeadingSkeleton,
  TableSkeleton,
} from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsPackagesLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Packages"
        description="The packages you sell. Pick one on a booking to fill its package and total; its quotation starts with what the package includes."
      />
      <div className="space-y-4">
        <SectionHeadingSkeleton action />
        <TableSkeleton rows={3} columns={3} />
      </div>
    </LoadingBody>
  );
}
