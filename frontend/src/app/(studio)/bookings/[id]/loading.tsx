import { LoadingBody } from "@/components/shared/page-skeletons";
import { DetailSkeleton } from "@/components/shared/states";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BookingsIdLoading() {
  return (
    <LoadingBody>
      <DetailSkeleton />
    </LoadingBody>
  );
}
