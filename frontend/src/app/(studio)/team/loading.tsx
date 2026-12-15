import {
  HeaderSkeleton,
  LoadingPage,
  SectionHeadingSkeleton,
  TableSkeleton,
} from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function TeamLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        title="Team"
        description="People who sign in to this studio. Freelance crew live on the Crew page."
        actions={1}
      />
      <div className="space-y-4">
        <SectionHeadingSkeleton band />
        <TableSkeleton rows={3} columns={4} />
      </div>
      <div className="space-y-4">
        <SectionHeadingSkeleton />
        <TableSkeleton rows={2} columns={3} />
      </div>
    </LoadingPage>
  );
}
