import { PageContainer, PageHeader } from "@/components/layout/page";
import { InvitationStudio } from "@/features/makers/video-maker";

export const metadata = { title: "Invitation maker" };

export default function PublicInvitationMakerPage() {
  return (
    <PageContainer>
      <PageHeader
        title="Invitation maker"
        description="Design a shareable invitation with a schedule, directions and WhatsApp RSVP."
      />
      <InvitationStudio />
    </PageContainer>
  );
}
