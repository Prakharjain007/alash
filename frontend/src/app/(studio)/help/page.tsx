import type { Metadata } from "next";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { HelpCenter } from "@/features/help/help-center";

export const metadata: Metadata = { title: "Help & FAQ" };

export default function HelpPage() {
  return (
    <PageContainer width="detail">
      <PageHeader
        title="Help & FAQ"
        description="Answers about bookings, billing, photos, selection, guest search, shares and your team. Can't find it? Ask us."
      />
      <HelpCenter />
    </PageContainer>
  );
}
