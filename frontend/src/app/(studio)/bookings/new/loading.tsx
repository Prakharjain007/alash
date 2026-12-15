import { FormSkeleton, HeaderSkeleton, LoadingPage } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function BookingsNewLoading() {
  return (
    <LoadingPage width="form">
      <HeaderSkeleton back={{ href: "/bookings", label: "Bookings" }} title="New booking" />
      <FormSkeleton sections={[3, 3, 2]} />
    </LoadingPage>
  );
}
