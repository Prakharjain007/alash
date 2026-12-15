import {
  HeaderSkeleton,
  LoadingPage,
  PanelSectionSkeleton,
  TabsSkeleton,
} from "@/components/shared/page-skeletons";
import { Skeleton } from "@/components/ui/skeleton";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BookingsIdPosterLoading() {
  return (
    <LoadingPage width="detail">
      <HeaderSkeleton title="QR poster" actions={2} />
      <TabsSkeleton variant="pill" count={3} />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <Skeleton aria-hidden className="aspect-[3/4] w-full max-w-xl rounded-2xl" />
        <PanelSectionSkeleton fields={3} />
      </div>
    </LoadingPage>
  );
}
