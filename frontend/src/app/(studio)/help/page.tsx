import type { Metadata } from "next";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { HelpCenter } from "@/features/help/help-center";

export const metadata: Metadata = { title: "Help & FAQ" };

export default function HelpPage() {
  return (
    <PageContainer>
      <PageHeader
        title="Help & FAQ"
        description="Short answers about how Studio Slate works. Search, or pick a topic."
      />
      <HelpCenter />
    </PageContainer>
  );
}
