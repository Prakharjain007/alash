import {
  ChipsSkeleton,
  HeaderSkeleton,
  LoadingPage,
  TableSkeleton,
} from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function GalleriesLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton title="Galleries" description="Every wedding's gallery, by where it stands." />
      <ChipsSkeleton count={5} search />
      <TableSkeleton rows={6} columns={5} />
    </LoadingPage>
  );
}
