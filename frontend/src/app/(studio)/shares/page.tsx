import { Plus } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { buttonVariants } from "@/components/ui/button";
import { ShareList } from "@/features/shares/share-list";

export const metadata: Metadata = { title: "Shares" };

export default function SharesPage() {
  return (
    <PageContainer>
      <PageHeader
        title="Shares"
        description="Send a few photos without a gallery: tick them in a folder on this computer, and only those upload behind a link people can view and download. Kept apart from albums and selections."
        actions={
          <Link href="/shares/new" className={buttonVariants()}>
            <Plus aria-hidden /> New share
          </Link>
        }
      />
      <ShareList emptyBody="Make a share to send ticked photos from this computer as a link." />
    </PageContainer>
  );
}
