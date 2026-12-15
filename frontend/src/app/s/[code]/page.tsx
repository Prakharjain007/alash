import type { Metadata } from "next";

import { StudioEvents } from "@/features/guest/studio-events";

export const metadata: Metadata = { title: "Spotlight", robots: { index: false } };

export default async function StudioQrPage({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  return <StudioEvents code={code} />;
}
