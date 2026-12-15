import { HeaderSkeleton, LoadingBody, PanelSectionSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsStudioLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Studio profile"
        description="Your studio's name, logo and contact details. Clients see them on galleries, quotes and invoices."
      />
      <PanelSectionSkeleton fields={1} />
      <PanelSectionSkeleton fields={4} />
      <PanelSectionSkeleton fields={3} />
    </LoadingBody>
  );
}
