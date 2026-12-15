import { CardSkeleton, LoadingPage } from "@/components/shared/page-skeletons";
import { Skeleton } from "@/components/ui/skeleton";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function AssistantLoading() {
  return (
    <LoadingPage width="detail" className="flex min-h-[70dvh] flex-col">
      {/* The assistant's chat: a title bar, a few turns, and the composer at the foot. */}
      <div aria-hidden className="flex items-center justify-between gap-3">
        <Skeleton className="h-7 w-48" />
        <Skeleton className="h-10 w-28 rounded-lg" />
      </div>
      <div aria-hidden className="flex-1 space-y-4">
        <Skeleton className="ml-auto h-10 w-2/5 rounded-2xl" />
        <CardSkeleton lines={4} className="w-4/5" />
        <Skeleton className="ml-auto h-10 w-1/3 rounded-2xl" />
      </div>
      <Skeleton aria-hidden className="h-14 w-full rounded-2xl" />
    </LoadingPage>
  );
}
