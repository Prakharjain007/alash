import { HeaderSkeleton, LoadingBody, PanelSectionSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsImportLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Import from a spreadsheet"
        description="Bring your clients, bookings and payments received from Excel or Google Sheets. You check every row before anything is saved."
      />
      <PanelSectionSkeleton rows={3} />
    </LoadingBody>
  );
}
