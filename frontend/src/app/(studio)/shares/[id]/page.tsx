import type { Metadata } from "next";

import { PageContainer } from "@/components/layout/page";
import { ShareDetail } from "@/features/shares/share-detail";

export const metadata: Metadata = { title: "Share" };

export default async function SharePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <PageContainer width="detail">
      <ShareDetail id={id} />
    </PageContainer>
  );
}
