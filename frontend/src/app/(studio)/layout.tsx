import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { MeProvider } from "@/features/auth/me-context";
import { getMe } from "@/lib/api/server";

export default async function StudioLayout({ children }: { children: ReactNode }) {
  const me = await getMe();
  if (!me) redirect("/login");
  if (!me.active_studio) redirect("/onboarding");
  if (me.active_studio.role === "owner" && !me.active_studio.onboarding_completed) redirect("/onboarding");
  return (
    <MeProvider me={me}>
      <AppShell>{children}</AppShell>
    </MeProvider>
  );
}
