import type { Metadata } from "next";

import { Home as HomePage } from "@/features/marketing/home/home";
import { PRODUCT_NAME } from "@/lib/brand";

export const metadata: Metadata = {
  title: { absolute: `${PRODUCT_NAME}: bookings, billing and photo delivery for wedding studios` },
  description:
    "Book functions and crew, bill with GST, let families choose their album and let guests find their photos with a selfie.",
  robots: { index: true, follow: true },
};

/**
 * The product landing page. Shown to everyone, signed in or not, so the logo always leads
 * here (owner request 2026-11-16); signed-in people reach their studio through "Sign in".
 */
export default function Home() {
  return <HomePage />;
}
