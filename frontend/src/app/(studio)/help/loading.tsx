import { HeaderSkeleton, LinkGroupsSkeleton, LoadingPage } from "@/components/shared/page-skeletons";
import { Skeleton } from "@/components/ui/skeleton";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function HelpLoading() {
  return (
    <LoadingPage width="detail">
      <HeaderSkeleton
        title="Help & FAQ"
        description="Answers about bookings, billing, photos, selection, guest search, shares and your team. Can't find it? Ask us."
      />
      <Skeleton aria-hidden className="h-11 w-full rounded-lg" />
      <LinkGroupsSkeleton groups={[5, 4]} />
    </LoadingPage>
  );
}
