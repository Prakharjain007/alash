"use client";

import { Panel } from "@/components/layout/page";
import { formatDate } from "@/lib/format";

import { useGallery } from "./api";
import { LockUploadsControl } from "./gallery-settings";

/** Closing the shoot: lock uploads once delivered, and how long the links keep working. */
export function LockUploads({ orderId }: { orderId: string }) {
  const gallery = useGallery(orderId);
  if (!gallery.data) return null;
  const g = gallery.data;
  return (
    <Panel className="space-y-3">
      <h3 className="text-subsection text-ink font-semibold">After delivery</h3>
      <LockUploadsControl g={g} orderId={orderId} />
      <p className="text-ink-muted text-caption">Gallery links work until {formatDate(g.expires_at)}.</p>
    </Panel>
  );
}
