"use client";

import { StudioAssistant } from "@/features/assistant/studio-assistant";
import { parseAssistantEntry } from "@/features/assistant/entry";
import { useMe } from "@/features/auth/me-context";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

function AssistantSurface() {
  const { active_studio, user } = useMe();
  const params = useSearchParams();
  const entry = parseAssistantEntry(params.get("from") ?? undefined, params.get("record") ?? undefined);
  return (
    <StudioAssistant
      key={`${active_studio?.id}:${entry?.prompt ?? ""}:${entry?.record?.id ?? ""}`}
      identity={active_studio ? [user.id, active_studio.id].join("/") : undefined}
      fullPage
      initialEntry={entry}
    />
  );
}

export default function AssistantPage() {
  return (
    <Suspense>
      <AssistantSurface />
    </Suspense>
  );
}
