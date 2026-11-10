import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Landing } from "@/features/marketing/landing";
import { getMe } from "@/lib/api/server";
import { PRODUCT_NAME } from "@/lib/brand";

export const metadata: Metadata = {
  title: { absolute: `${PRODUCT_NAME}: bookings, billing and photo delivery for wedding studios` },
  description:
    "Book functions and crew, bill with GST, let families choose their album and let guests find their photos with a selfie.",
  robots: { index: true, follow: true },
};

/** Signed-in people go straight to their studio; everyone else sees the landing page. */
export default async function Home() {
  const me = await getMe();
  if (me) redirect(me.active_studio ? "/dashboard" : "/onboarding");
  return <Landing />;
}
