import type { Metadata } from "next";
import { Suspense } from "react";

import { studioPageMetadata } from "@/lib/api/server";
import { GalleryApp } from "@/features/gallery/client/gallery-app";

export async function generateMetadata({ params }: { params: Promise<{ code: string }> }): Promise<Metadata> {
  const { code } = await params;
  return studioPageMetadata(
    `/api/v1/g/${encodeURIComponent(code)}`,
    (d) => ({
      title: typeof d.title === "string" ? d.title : undefined,
      studio: typeof d.studio_name === "string" ? d.studio_name : undefined,
    }),
    "Gallery",
  );
}

export default async function GalleryPage({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  return (
    <Suspense>
      <GalleryApp code={code} />
    </Suspense>
  );
}
