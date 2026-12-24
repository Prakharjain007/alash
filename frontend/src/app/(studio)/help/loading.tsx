import { HeaderSkeleton, LinkGroupsSkeleton, LoadingPage } from "@/components/shared/page-skeletons";
import { Skeleton } from "@/components/ui/skeleton";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function HelpLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        title="Help & FAQ"
        description="Short answers about how Studio Slate works. Search, or pick a topic."
      />
      <div className="grid gap-8 xl:grid-cols-[minmax(0,1fr)_23rem]">
        <div className="min-w-0 space-y-5">
          <Skeleton aria-hidden className="h-11 w-full rounded-full" />
          <LinkGroupsSkeleton groups={[7]} />
        </div>
        <Skeleton aria-hidden className="hidden h-96 rounded-2xl xl:block" />
      </div>
    </LoadingPage>
  );
}
