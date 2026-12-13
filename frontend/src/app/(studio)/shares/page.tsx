import { Plus } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { buttonVariants } from "@/components/ui/button-variants";
import { ShareList } from "@/features/shares/share-list";

export const metadata: Metadata = { title: "Shares" };

export default function SharesPage() {
  return (
    <PageContainer>
      <PageHeader
        title="Shares"
        description="Send anything without a gallery: ticked photos, RAW files, edits, video or documents, behind one link people can view and download. Originals stay in your Google Drive. Kept apart from albums, selection and guest face search."
        actions={
          <Link href="/shares/new" className={buttonVariants()}>
            <Plus aria-hidden /> New share
          </Link>
        }
      />
      <ShareList emptyBody="Make a share to send photos or any files from this computer as a link." />
    </PageContainer>
  );
}
