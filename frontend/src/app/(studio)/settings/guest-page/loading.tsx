import { FormSkeleton, HeaderSkeleton, LoadingBody } from "@/components/shared/page-skeletons";
import { Skeleton } from "@/components/ui/skeleton";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsGuestPageLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton title="Guest page" />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <FormSkeleton sections={[3, 2, 2]} />
        <Skeleton aria-hidden className="hidden h-[36rem] rounded-2xl lg:block" />
      </div>
    </LoadingBody>
  );
}
