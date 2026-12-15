import { HeaderSkeleton, LoadingBody, PanelSectionSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsDataLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Data and privacy"
        description="Download a copy of your studio's records, or delete them. Guest selfies are never stored, and faceprints are deleted when an event expires."
      />
      <PanelSectionSkeleton rows={2} />
      <PanelSectionSkeleton rows={2} />
    </LoadingBody>
  );
}
