import { HeaderSkeleton, LoadingBody, PanelSectionSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsBillingLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Billing and invoices"
        description="Letterheads for quotations, invoices and receipts, your terms library, and the passcode that guards billing pages."
      />
      <PanelSectionSkeleton fields={2} action />
      <PanelSectionSkeleton rows={2} action />
      <PanelSectionSkeleton fields={1} />
    </LoadingBody>
  );
}
