import { CardSkeleton, HeaderSkeleton, LoadingPage, TableSkeleton } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SharesIdLoading() {
  return (
    <LoadingPage width="detail">
      <HeaderSkeleton back={{ href: "/shares", label: "Shares" }} meta actions={2} />
      <CardSkeleton lines={3} />
      <TableSkeleton rows={5} columns={3} />
    </LoadingPage>
  );
}
