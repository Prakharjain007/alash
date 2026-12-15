import type { Metadata } from "next";

import { FeaturesHub } from "@/features/marketing/features/hub";

export const metadata: Metadata = {
  title: "Features",
  description:
    "Studio Slate features for wedding photography studios: Spotlight, the AI face search for guests, album photo selection, a quotation maker and event dates with clash warnings.",
  robots: { index: true, follow: true },
};

export default function FeaturesPage() {
  return <FeaturesHub />;
}
