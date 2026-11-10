import type { Metadata } from "next";
import { Suspense } from "react";

import { GalleryApp } from "@/features/gallery/client/gallery-app";

export const metadata: Metadata = { title: "Gallery", robots: { index: false } };

export default async function GalleryPage({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  return (
    <Suspense>
      <GalleryApp code={code} />
    </Suspense>
  );
}
