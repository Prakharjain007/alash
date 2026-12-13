import { PageContainer, PageHeader } from "@/components/layout/page";
import { InvitationStudio } from "@/features/makers/video-maker";

export const metadata = { title: "Invitation maker" };

export default function PublicInvitationMakerPage() {
  return (
    <PageContainer className="mx-auto px-4 pt-24 sm:px-6">
      <PageHeader
        title="Invitation maker"
        description="Design a shareable invitation with a schedule, directions and WhatsApp RSVP."
      />
      <InvitationStudio />
    </PageContainer>
  );
}
