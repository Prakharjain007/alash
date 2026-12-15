import {
  CardSkeleton,
  ListCardsSkeleton,
  LoadingPage,
  SectionHeadingSkeleton,
  SplitSkeleton,
} from "@/components/shared/page-skeletons";
import { Skeleton } from "@/components/ui/skeleton";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function TodayLoading() {
  return (
    <LoadingPage>
      {/* The oxblood masthead: big day number, weekday and the one-line summary. */}
      <Skeleton aria-hidden className="h-52 w-full rounded-2xl sm:h-56" />
      <SplitSkeleton
        main={
          <>
            <SectionHeadingSkeleton />
            <ListCardsSkeleton cards={3} rows={2} />
          </>
        }
        side={
          <>
            <CardSkeleton lines={3} />
            <CardSkeleton lines={4} />
          </>
        }
      />
    </LoadingPage>
  );
}
