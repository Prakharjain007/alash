import { LoadingBody, TableSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BillingSuppliersLoading() {
  return (
    <LoadingBody>
      <TableSkeleton rows={5} columns={4} />
    </LoadingBody>
  );
}
