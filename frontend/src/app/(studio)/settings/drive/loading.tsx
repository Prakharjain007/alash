import {
  CardSkeleton,
  HeaderSkeleton,
  LoadingBody,
  PanelSectionSkeleton,
} from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsDriveLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Google Drive"
        description="Where your originals live. Galleries use smaller web copies; full-size files go to your Drive."
      />
      <PanelSectionSkeleton rows={2} action />
      <CardSkeleton lines={4} />
    </LoadingBody>
  );
}
