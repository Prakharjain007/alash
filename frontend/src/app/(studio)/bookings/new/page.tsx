import type { Metadata } from "next";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { BookingForm } from "@/features/bookings/booking-form";

export const metadata: Metadata = { title: "New booking" };

export default async function NewBookingPage({
  searchParams,
}: {
  searchParams: Promise<{ client?: string; stage?: string; lead?: string }>;
}) {
  const { client, stage, lead } = await searchParams;
  return (
    <PageContainer width="form">
      <PageHeader back={{ href: "/bookings", label: "Bookings" }} title="New booking" />
      <BookingForm
        initialClientId={client}
        initialStage={stage === "query" ? "quoted" : "confirmed"}
        initialLeadId={lead}
      />
    </PageContainer>
  );
}
