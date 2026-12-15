import { HeaderSkeleton, LoadingPage, TableSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SharesLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        title="Shares"
        description="Send anything without a gallery: ticked photos, RAW files, edits, video or documents, behind one link people can view and download. Originals stay in your Google Drive. Kept apart from albums, selection and guest face search."
        actions={1}
      />
      <TableSkeleton rows={5} columns={4} />
    </LoadingPage>
  );
}
