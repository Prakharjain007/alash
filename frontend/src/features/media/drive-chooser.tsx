"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { HardDrive } from "lucide-react";
import { toast } from "sonner";

import { NativeSelect } from "@/components/ui/native-select";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

import { mediaKeys, useDriveStatus } from "./api";

/**
 * Where this booking's originals go when the studio has more than one Google Drive: a choice for
 * the whole booking, and an override for the folder that is open. Hidden with a single Drive.
 */
export function DriveChooser({
  orderId,
  folder,
  canManage,
}: {
  orderId: string;
  folder: S["FolderOut"] | null;
  canManage: boolean;
}) {
  const qc = useQueryClient();
  const drive = useDriveStatus();
  const accounts = (drive.data?.accounts ?? []).filter((a) => a.status === "active");
  const orderDrive = useQuery({
    queryKey: ["media", "order-drive", orderId],
    queryFn: () =>
      call(api.GET("/api/v1/media/orders/{order_id}/drive", { params: { path: { order_id: orderId } } })),
    enabled: accounts.length > 1,
  });
  if (accounts.length < 2 || !orderDrive.data) return null;
  const fallback = accounts.find((a) => a.is_default) ?? accounts[0];

  async function setBooking(value: string) {
    try {
      await call(
        api.PUT("/api/v1/media/orders/{order_id}/drive", {
          params: { path: { order_id: orderId } },
          body: { connection_id: value || null },
        }),
      );
      await qc.invalidateQueries({ queryKey: ["media", "order-drive", orderId] });
      toast.success("New originals for this booking will go to the chosen Drive");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't change the Drive.");
    }
  }

  async function setFolder(value: string) {
    if (!folder) return;
    try {
      await call(
        api.PATCH("/api/v1/media/folders/{folder_id}", {
          params: { path: { folder_id: folder.id } },
          body: { drive_connection_id: value || null },
        }),
      );
      await qc.invalidateQueries({ queryKey: mediaKeys.folders(orderId) });
      toast.success(`New originals in ${folder.name} will go to the chosen Drive`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't change the Drive.");
    }
  }

  return (
    <div className="border-line bg-surface grid gap-3 rounded-xl border p-4 sm:grid-cols-[auto_1fr_1fr] sm:items-end">
      <HardDrive className="text-burgundy hidden size-5 self-center sm:block" aria-hidden />
      <div className="space-y-1.5">
        <label htmlFor="booking-drive" className="text-ink block text-sm font-medium">
          Originals for this booking go to
        </label>
        <NativeSelect
          id="booking-drive"
          value={orderDrive.data.connection_id ?? ""}
          disabled={!canManage}
          onChange={(e) => void setBooking(e.target.value)}
        >
          <option value="">Studio default ({fallback.google_email})</option>
          {accounts.map((a) => (
            <option key={a.id} value={a.id}>
              {a.google_email}
            </option>
          ))}
        </NativeSelect>
      </div>
      {folder ? (
        <div className="space-y-1.5">
          <label htmlFor="folder-drive" className="text-ink block text-sm font-medium">
            {folder.name} folder goes to
          </label>
          <NativeSelect
            id="folder-drive"
            value={folder.drive_connection_id ?? ""}
            disabled={!canManage}
            onChange={(e) => void setFolder(e.target.value)}
          >
            <option value="">Same as the booking</option>
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.google_email}
              </option>
            ))}
          </NativeSelect>
        </div>
      ) : null}
      <p className="text-ink-muted text-caption sm:col-span-3">
        Applies to photos uploaded from now on. Photos already saved stay in the Drive they are in.
      </p>
    </div>
  );
}
