import {
  ChipsSkeleton,
  HeaderSkeleton,
  LoadingPage,
  RecordCardsSkeleton,
} from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function LeadsLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        title="Leads"
        description="People who enquired on your studio page, in a gallery or on the guest page. Turn one into a booking: their date and message carry over, and the quotation opens once you save."
        meta
        actions={2}
      />
      <ChipsSkeleton count={5} />
      <RecordCardsSkeleton count={4} wide />
    </LoadingPage>
  );
}
