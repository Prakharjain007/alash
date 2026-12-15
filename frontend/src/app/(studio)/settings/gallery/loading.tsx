import { HeaderSkeleton, LinkGroupsSkeleton, LoadingBody } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsGalleryLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Gallery defaults"
        description="Every new gallery starts with these. Galleries you already have keep their own settings; change those on the booking."
      />
      <LinkGroupsSkeleton groups={[4, 4]} />
    </LoadingBody>
  );
}
