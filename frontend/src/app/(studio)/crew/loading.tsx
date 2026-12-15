import { HeaderSkeleton, LoadingPage, TableSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function CrewLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        title="Crew"
        description="Freelancers you hire per function. They don't need an account; send them details on WhatsApp."
        actions={3}
      />
      <TableSkeleton rows={6} columns={5} />
    </LoadingPage>
  );
}
