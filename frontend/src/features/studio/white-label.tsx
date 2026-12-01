"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { SettingSwitch } from "@/components/shared/setting-row";
import { keys, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

/** White label: client pages, titles, link previews and emails carry only the studio's brand. */
export function WhiteLabelSetting({ studio }: { studio: S["StudioOut"] }) {
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);

  async function change(on: boolean) {
    setBusy(true);
    try {
      const saved = await call(api.PATCH("/api/v1/studios/current", { body: { white_label: on } }));
      qc.setQueryData(keys.studio, saved);
      toast.success(on ? "Your pages now carry only your brand" : "White label off");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't change it.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Panel>
      <SettingSwitch
        label="Only my brand on client pages"
        help="Galleries, guest pages, your studio page and shared documents show your name and logo only; page titles and link previews use your studio name; emails to clients come from your studio name without our sign-off. Your own web address for these pages is set up separately."
        checked={studio.white_label ?? false}
        disabled={busy}
        onChange={change}
      />
    </Panel>
  );
}
