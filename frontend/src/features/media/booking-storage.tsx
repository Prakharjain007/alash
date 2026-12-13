"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Cloud, ExternalLink, HardDrive } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { CopyButton } from "@/components/shared/copy-button";
import { Field } from "@/components/shared/form-layout";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useCan } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";

const storageKey = (orderId: string) => ["bookings", orderId, "storage"] as const;

function Row({
  icon: Icon,
  label,
  children,
  action,
}: {
  icon: typeof Cloud;
  label: string;
  children: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-2 px-5 py-3">
      <span className="bg-peacock-subtle text-peacock grid size-9 shrink-0 place-items-center rounded-lg">
        <Icon className="size-4" aria-hidden />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-ink-muted text-caption">{label}</p>
        <div className="text-ink text-sm wrap-anywhere">{children}</div>
      </div>
      {action ? <div className="flex shrink-0 items-center gap-1">{action}</div> : null}
    </li>
  );
}

/**
 * Where this booking's originals are kept: the Google Drive folder the app saves them to (worked out
 * from the booking's Drive), and the hard disk and folder the studio names, or the desktop cull app
 * reports when it hands the event off.
 */
export function BookingStorage({ orderId }: { orderId: string }) {
  const can = useCan();
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [disk, setDisk] = useState("");
  const [path, setPath] = useState("");
  const q = useQuery({
    queryKey: storageKey(orderId),
    queryFn: () =>
      call(api.GET("/api/v1/bookings/{order_id}/storage", { params: { path: { order_id: orderId } } })),
  });
  const save = useMutation({
    mutationFn: (body: S["StorageIn"]) =>
      call(
        api.PATCH("/api/v1/bookings/{order_id}/storage", { params: { path: { order_id: orderId } }, body }),
      ),
    onSuccess: (data) => {
      qc.setQueryData(storageKey(orderId), data);
      setEditing(false);
      toast.success("Storage saved");
    },
    onError: (e) => showError(e, "Couldn't save where the originals are."),
  });
  if (!q.data) return null;
  const s = q.data;
  const canEdit = can("bookings.write");
  const open = () => {
    setDisk(s.disk ?? "");
    setPath(s.local_path ?? "");
    setEditing(true);
  };

  return (
    <Panel flush>
      <h3 className="text-subsection text-ink border-line border-b px-5 py-3 font-semibold">
        Where originals are kept
      </h3>
      <ul className="divide-line divide-y" aria-label="Where originals are kept">
        {s.drives.length === 0 ? (
          <Row icon={Cloud} label="Cloud">
            <span className="text-ink-muted">No Google Drive connected yet</span>
          </Row>
        ) : (
          s.drives.map((d) => (
            <Row
              key={d.account ?? d.path}
              icon={Cloud}
              label={`Google Drive${d.account ? ` · ${d.account}` : ""}${d.url ? "" : " · when the first original arrives"}`}
              action={
                d.url ? (
                  <a
                    href={d.url}
                    target="_blank"
                    rel="noreferrer"
                    className={buttonVariants({ size: "sm", variant: "ghost" })}
                  >
                    Open <ExternalLink className="size-3.5" aria-hidden />
                  </a>
                ) : null
              }
            >
              <span className="font-medium">{d.path}</span>
            </Row>
          ))
        )}
        <Row
          icon={HardDrive}
          label="Hard disk"
          action={
            <>
              {s.local_path ? (
                <CopyButton
                  text={s.local_path}
                  aria-label="Copy folder path"
                  size="icon-sm"
                  variant="ghost"
                />
              ) : null}
              {canEdit ? (
                <Button size="sm" variant="outline" onClick={open}>
                  {s.disk || s.local_path ? "Edit" : "Add disk"}
                </Button>
              ) : null}
            </>
          }
        >
          {s.disk || s.local_path ? (
            <>
              <span className="font-medium">{s.disk ?? "Disk not named"}</span>
              {s.local_path ? (
                <span className="text-ink-soft block font-mono text-xs">{s.local_path}</span>
              ) : null}
            </>
          ) : (
            <span className="text-ink-muted">
              Not recorded. Name the disk so anyone can find the RAWs later.
            </span>
          )}
        </Row>
      </ul>

      <Dialog open={editing} onOpenChange={setEditing}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Hard disk for this booking</DialogTitle>
            <DialogDescription>
              The desktop cull app fills in the folder when it uploads the event. Name the disk the way
              it&apos;s labelled on your shelf.
            </DialogDescription>
          </DialogHeader>
          <form
            id="storage-form"
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              save.mutate({ disk: disk.trim() || null, local_path: path.trim() || null });
            }}
          >
            <Field label="Hard disk" htmlFor="storage-disk" hint="For example: Disk 07, WD 4 TB, shelf B">
              <Input
                id="storage-disk"
                maxLength={120}
                value={disk}
                onChange={(e) => setDisk(e.target.value)}
              />
            </Field>
            <Field
              label="Folder on the disk"
              htmlFor="storage-path"
              hint="Optional. For example: E:\2027\Nisha & Arjun"
            >
              <Input
                id="storage-path"
                maxLength={400}
                value={path}
                onChange={(e) => setPath(e.target.value)}
              />
            </Field>
          </form>
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditing(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              form="storage-form"
              state={save.status === "idle" ? undefined : save.status}
            >
              Save
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Panel>
  );
}
