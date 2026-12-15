import {
  HeaderSkeleton,
  ListCardsSkeleton,
  LoadingPage,
  TabsSkeleton,
} from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function DeliverablesLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        title="Deliverables"
        description="Albums, films, teasers and prints across every booking: who's on each and what's late."
      />
      <TabsSkeleton variant="pill" count={3} />
      <ListCardsSkeleton cards={3} rows={3} />
    </LoadingPage>
  );
}
