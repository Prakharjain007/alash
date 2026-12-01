import type { Metadata } from "next";

import { studioPageMetadata } from "@/lib/api/server";
import { StudioPublicPage } from "@/features/profile/public-page";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const meta = await studioPageMetadata(
    `/api/v1/p/${encodeURIComponent(slug)}`,
    (d) => ({
      title: typeof d.headline === "string" ? d.headline : undefined,
      studio: typeof d.studio_name === "string" ? d.studio_name : undefined,
    }),
    "Studio",
  );
  // The studio page is the one public page meant to be found.
  return { ...meta, robots: { index: true } };
}

export default async function PublicStudioPageRoute({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ via?: string }>;
}) {
  const [{ slug }, { via }] = await Promise.all([params, searchParams]);
  return <StudioPublicPage slug={slug} channel={via} />;
}
