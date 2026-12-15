import { FormSkeleton, HeaderSkeleton, LoadingPage } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function InvitationsLoading() {
  return (
    <LoadingPage>
      <HeaderSkeleton
        title="Invitation maker"
        description="Create an invitation link with a schedule, directions and WhatsApp RSVP."
      />
      <FormSkeleton sections={[3, 3, 2]} />
    </LoadingPage>
  );
}
