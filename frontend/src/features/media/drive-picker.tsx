"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

/* Google Picker lets the user choose existing Drive photos; under the drive.file scope the app
   can then read exactly those files (ADR 0005). Both scripts come from Google. */

type PickerWindow = Window & {
  gapi?: { load: (name: string, cb: () => void) => void };
  google?: {
    accounts: { oauth2: { initTokenClient: (cfg: object) => { requestAccessToken: () => void } } };
    picker: {
      PickerBuilder: new () => PickerBuilder;
      ViewId: { DOCS_IMAGES: string };
      DocsView: new (id: string) => { setIncludeFolders: (v: boolean) => unknown };
      Feature: { MULTISELECT_ENABLED: string };
      Action: { PICKED: string };
    };
  };
};
type PickerBuilder = {
  addView: (v: unknown) => PickerBuilder;
  enableFeature: (f: string) => PickerBuilder;
  setOAuthToken: (t: string) => PickerBuilder;
  setDeveloperKey: (k: string) => PickerBuilder;
  setAppId: (id: string) => PickerBuilder;
  setCallback: (cb: (data: { action: string; docs?: { id: string }[] }) => void) => PickerBuilder;
  build: () => { setVisible: (v: boolean) => void };
};

function loadScript(src: string): Promise<void> {
  return new Promise((resolve, reject) => {
    if (document.querySelector(`script[src="${src}"]`)) return resolve();
    const s = document.createElement("script");
    s.src = src;
    s.async = true;
    s.onload = () => resolve();
    s.onerror = () => reject(new Error(`couldn't load ${src}`));
    document.head.appendChild(s);
  });
}

export function DriveImportButton({ folderId, onQueued }: { folderId: string; onQueued: () => void }) {
  const config = useQuery({
    queryKey: ["media", "picker"],
    queryFn: () => call(api.GET("/api/v1/media/drive/picker")),
    staleTime: Infinity,
  });
  const [busy, setBusy] = useState(false);
  if (!config.data?.client_id || !config.data.api_key || !config.data.app_id) return null;
  const { client_id: clientId, api_key: apiKey, app_id: appId } = config.data;

  async function importIds(ids: string[]) {
    try {
      const result = await call(
        api.POST("/api/v1/media/folders/{folder_id}/drive-import", {
          params: { path: { folder_id: folderId } },
          body: { file_ids: ids },
        }),
      );
      toast.success(`${result.queued} photos are being imported from Drive.`);
      onQueued();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't import from Drive.");
    }
  }

  async function open() {
    setBusy(true);
    try {
      await Promise.all([
        loadScript("https://apis.google.com/js/api.js"),
        loadScript("https://accounts.google.com/gsi/client"),
      ]);
      const w = window as PickerWindow;
      await new Promise<void>((resolve) => w.gapi!.load("picker", resolve));
      const tokenClient = w.google!.accounts.oauth2.initTokenClient({
        client_id: clientId,
        scope: "https://www.googleapis.com/auth/drive.file",
        callback: (response: { access_token?: string }) => {
          if (!response.access_token) return setBusy(false);
          const g = w.google!.picker;
          const view = new g.DocsView(g.ViewId.DOCS_IMAGES);
          view.setIncludeFolders(true);
          new g.PickerBuilder()
            .addView(view)
            .enableFeature(g.Feature.MULTISELECT_ENABLED)
            .setOAuthToken(response.access_token)
            .setDeveloperKey(apiKey)
            .setAppId(appId)
            .setCallback((data) => {
              if (data.action === g.Action.PICKED && data.docs?.length)
                void importIds(data.docs.map((d) => d.id));
              if (data.action !== "loaded") setBusy(false);
            })
            .build()
            .setVisible(true);
        },
      });
      tokenClient.requestAccessToken();
    } catch {
      toast.error("Google Drive couldn't open. Check your connection and try again.");
      setBusy(false);
    }
  }

  return (
    <Button type="button" variant="outline" disabled={busy} onClick={open}>
      {busy ? "Opening Drive…" : "Import from Google Drive"}
    </Button>
  );
}
