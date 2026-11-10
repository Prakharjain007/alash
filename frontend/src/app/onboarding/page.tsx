import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { getMe } from "@/lib/api/server";

import { Onboarding } from "./onboarding";

export const metadata: Metadata = { title: "Set up your studio" };

export default async function OnboardingPage() {
  const me = await getMe();
  if (!me) redirect("/login?next=/onboarding");
  if (me.active_studio && (me.active_studio.onboarding_completed || me.active_studio.role !== "owner")) {
    redirect("/dashboard");
  }
  return <Onboarding me={me} />;
}
