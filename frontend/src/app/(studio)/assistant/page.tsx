"use client";

import { StudioAssistant } from "@/features/assistant/studio-assistant";
import { useMe } from "@/features/auth/me-context";

export default function AssistantPage() {
  const { active_studio } = useMe();
  return <StudioAssistant key={active_studio?.id} fullPage />;
}
