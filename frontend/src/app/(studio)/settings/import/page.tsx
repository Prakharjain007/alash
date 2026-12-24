import { PageHeader } from "@/components/layout/page";
import { ImportWizard } from "@/features/imports/import-wizard";

/** Move to Studio Slate from Excel or Google Sheets without retyping. */
export default function ImportPage() {
  return (
    <>
      <PageHeader
        title="Import from a spreadsheet"
        description="Bring your clients, bookings and payments received from Excel or Google Sheets. You check every row before anything is saved."
      />
      <ImportWizard />
    </>
  );
}
