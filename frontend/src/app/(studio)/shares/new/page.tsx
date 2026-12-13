import type { Metadata } from "next";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { NewShare } from "@/features/shares/new-share";

export const metadata: Metadata = { title: "New share" };

export default async function NewSharePage({ searchParams }: { searchParams: Promise<{ order?: string }> }) {
  const { order } = await searchParams;
  return (
    <PageContainer width="detail">
      <PageHeader
        back={
          order
            ? { href: `/bookings/${order}?tab=photos`, label: "Booking" }
            : { href: "/shares", label: "Shares" }
        }
        title="New share"
        description="Tick photos in a folder on this computer and add any other files. Only those upload, and you get a link to send."
      />
      <NewShare orderId={order} />
    </PageContainer>
  );
}
