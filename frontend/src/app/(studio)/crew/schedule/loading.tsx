import {
  HeaderSkeleton,
  ListCardsSkeleton,
  LoadingPage,
  TabsSkeleton,
} from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function CrewScheduleLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        back={{ href: "/crew", label: "Crew" }}
        title="Crew schedule"
        description="Who is shooting what, across every booking. Functions with nobody on them are listed first."
        actions={1}
      />
      <TabsSkeleton variant="pill" count={3} />
      <ListCardsSkeleton cards={3} rows={3} />
    </LoadingPage>
  );
}
