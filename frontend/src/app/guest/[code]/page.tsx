import type { Metadata } from "next";

import { GuestApp } from "@/features/guest/guest-app";

export const metadata: Metadata = { title: "Find your photos", robots: { index: false } };

export default async function GuestPage({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  return <GuestApp code={code} />;
}
