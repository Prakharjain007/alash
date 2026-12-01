import type { Metadata } from "next";

import { studioPageMetadata } from "@/lib/api/server";
import { GuestApp } from "@/features/guest/guest-app";

export async function generateMetadata({ params }: { params: Promise<{ code: string }> }): Promise<Metadata> {
  const { code } = await params;
  return studioPageMetadata(
    `/api/v1/guest/${encodeURIComponent(code)}`,
    (d) => ({
      title: typeof d.title === "string" ? `Find your photos: ${d.title}` : undefined,
      studio: typeof d.studio_name === "string" ? d.studio_name : undefined,
    }),
    "Find your photos",
  );
}

export default async function GuestPage({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  return <GuestApp code={code} />;
}
