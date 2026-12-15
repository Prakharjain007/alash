import { HeaderSkeleton, LinkGroupsSkeleton, LoadingBody } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton title="Settings" description="Your studio, galleries, money and data, in one place." />
      <LinkGroupsSkeleton groups={[5, 4, 3, 3]} />
    </LoadingBody>
  );
}
