import type { Metadata } from "next";

import { QuoteAccept } from "@/features/billing/quote-accept";

export const metadata: Metadata = { title: { absolute: "Your document" }, robots: { index: false } };

export default async function QuotationPage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  return <QuoteAccept token={token} />;
}
