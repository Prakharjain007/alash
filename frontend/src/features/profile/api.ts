import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

export type Via = S["PageTrackIn"]["via"];

/** Channel links, in the order the settings page lists them. */
export const VIA_LABEL: Record<Via, string> = {
  direct: "Direct link",
  instagram: "Instagram",
  facebook: "Facebook",
  whatsapp: "WhatsApp",
  google: "Google",
  website: "Website",
  qr: "QR code",
  embed: "Website form",
  other: "Other",
};

export function useStudioPage() {
  return useQuery({ queryKey: ["studio-page"], queryFn: () => call(api.GET("/api/v1/profile")) });
}

export function useSaveStudioPage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: S["StudioPageIn"]) => call(api.PUT("/api/v1/profile", { body })),
    onSuccess: (data) => qc.setQueryData(["studio-page"], data),
  });
}

export function useEnquiryFunnel() {
  return useQuery({
    queryKey: ["studio-page", "funnel"],
    queryFn: () => call(api.GET("/api/v1/profile/funnel")),
  });
}

/** Uploads one photo for the public page; returns its storage key. */
export async function uploadPagePhoto(file: File): Promise<string> {
  const type = file.type as S["PagePhotoUploadIn"]["content_type"];
  const ticket = await call(
    api.POST("/api/v1/profile/photos/upload", { body: { content_type: type, size_bytes: file.size } }),
  );
  const put = await fetch(ticket.upload_url, { method: ticket.method, headers: ticket.headers, body: file });
  if (!put.ok) throw new Error("upload failed");
  return ticket.key;
}

export function channelLink(url: string, via: Via): string {
  return via === "direct" ? url : `${url}?via=${via}`;
}
