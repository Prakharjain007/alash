import type { Metadata } from "next";

import { EmbeddedEnquiry } from "@/features/profile/public-page";

export const metadata: Metadata = { title: { absolute: "Enquire" }, robots: { index: false } };

/** The enquiry form alone, for a studio's own website. The only page that may be framed. */
export default async function EmbeddedEnquiryRoute({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return <EmbeddedEnquiry slug={slug} />;
}
