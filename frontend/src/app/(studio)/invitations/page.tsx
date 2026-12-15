import { PageContainer, PageHeader } from "@/components/layout/page";
import { InvitationStudio } from "@/features/makers/video-maker";
import { getMe } from "@/lib/api/server";

export default async function InvitationsPage({ searchParams }: PageProps<"/invitations">) {
  const { booking } = await searchParams;
  const bookingId = typeof booking === "string" && /^[0-9a-f-]{36}$/i.test(booking) ? booking : undefined;
  const studioId = (await getMe())?.active_studio?.id;
  return (
    <PageContainer>
      <PageHeader
        title="Invitation maker"
        description="Create an invitation link with a schedule, directions and WhatsApp RSVP."
      />
      <InvitationStudio studioId={studioId} bookingId={bookingId} />
    </PageContainer>
  );
}
