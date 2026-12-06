import type { Metadata } from "next";

import { PublicShare } from "@/features/shares/public-share";

export const metadata: Metadata = { title: "Photos", robots: { index: false } };

export default async function SharePage({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  return <PublicShare code={code} />;
}
