"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, EyeOff, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { DatePicker } from "@/components/shared/date-picker";
import { Field } from "@/components/shared/form-layout";
import { SettingSwitch } from "@/components/shared/setting-row";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { useMembers, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

export type Deliverable = S["DeliverableOut"];
type Status = Deliverable["status"];

export const STATUSES: {
  value: Status;
  label: string;
  variant: "neutral" | "info" | "warning" | "success";
}[] = [
  { value: "not_started", label: "Not started", variant: "neutral" },
  { value: "editing", label: "Editing", variant: "info" },
  { value: "client_review", label: "With the family", variant: "warning" },
  { value: "changes", label: "Making changes", variant: "info" },
  { value: "ready", label: "Ready", variant: "success" },
  { value: "delivered", label: "Delivered", variant: "success" },
];
const STATUS = Object.fromEntries(STATUSES.map((s) => [s.value, s])) as Record<
  Status,
  (typeof STATUSES)[number]
>;

export function StatusBadge({ d }: { d: Deliverable }) {
  return (
    <span className="flex items-center gap-1.5">
      <Badge variant={STATUS[d.status].variant}>{STATUS[d.status].label}</Badge>
      {d.late ? <Badge variant="destructive">Late</Badge> : null}
    </span>
  );
}

/** Edit one deliverable. Owners and managers change everything; the assignee only status, link and notes. */
export function DeliverableDialog({
  d,
  orderId,
  full,
  onClose,
  onSaved,
}: {
  d?: Deliverable;
  orderId: string;
  full: boolean;
  onClose: () => void;
  onSaved: () => void;
}) {
  const members = useMembers();
  const [v, setV] = useState({
    name: d?.name ?? "",
    status: d?.status ?? ("not_started" as Status),
    assignee: d?.assignee_membership_id ?? "",
    due: d?.due_on ?? "",
    link: d?.link ?? "",
    internal: d?.internal_note ?? "",
    client: d?.client_note ?? "",
    visible: d?.client_visible ?? true,
  });
  const [busy, setBusy] = useState(false);
  const set = <K extends keyof typeof v>(k: K, value: (typeof v)[K]) => setV((x) => ({ ...x, [k]: value }));
  const badLink = Boolean(v.link.trim()) && !/^https?:\/\//.test(v.link.trim());

  async function save() {
    setBusy(true);
    const body: S["DeliverableIn"] = {
      name: v.name.trim(),
      status: v.status,
      assignee_membership_id: v.assignee || null,
      due_on: v.due || null,
      link: v.link.trim() || null,
      internal_note: v.internal.trim() || null,
      client_note: v.client.trim() || null,
      client_visible: v.visible,
    };
    try {
      if (d)
        await call(
          api.PUT("/api/v1/deliverables/{deliverable_id}", {
            params: { path: { deliverable_id: d.id } },
            body,
          }),
        );
      else
        await call(
          api.POST("/api/v1/bookings/{order_id}/deliverables", {
            params: { path: { order_id: orderId } },
            body,
          }),
        );
      toast.success(d ? "Deliverable updated" : "Deliverable added");
      onSaved();
      onClose();
    } catch (e) {
      toast.error(
        e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : "Couldn't save.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{d ? d.name : "Add a deliverable"}</DialogTitle>
          <DialogDescription>
            {d ? `${d.order_title}` : "Album, film, teaser, reels, prints: anything you've promised."}
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          {full ? (
            <Field label="Name" required htmlFor="dl-name">
              <Input
                id="dl-name"
                value={v.name}
                maxLength={120}
                onChange={(e) => set("name", e.target.value)}
              />
            </Field>
          ) : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Status" htmlFor="dl-status">
              <NativeSelect
                id="dl-status"
                value={v.status}
                onChange={(e) => set("status", e.target.value as Status)}
              >
                {STATUSES.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </NativeSelect>
            </Field>
            {full ? (
              <Field label="Due" htmlFor="dl-due">
                <DatePicker id="dl-due" value={v.due} onChange={(x) => set("due", x)} />
              </Field>
            ) : null}
          </div>
          {full ? (
            <Field label="Who's doing it" htmlFor="dl-who">
              <NativeSelect id="dl-who" value={v.assignee} onChange={(e) => set("assignee", e.target.value)}>
                <option value="">Nobody yet</option>
                {(members.data ?? []).map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.full_name ?? m.email}
                  </option>
                ))}
              </NativeSelect>
            </Field>
          ) : null}
          <Field
            label="Link"
            htmlFor="dl-link"
            hint="Where it can be seen, e.g. the album proof or film link. The family gets it once it's with them, ready or delivered."
            error={badLink ? "Start with https://" : undefined}
          >
            <Input id="dl-link" type="url" value={v.link} onChange={(e) => set("link", e.target.value)} />
          </Field>
          <Field label="Note for the team" htmlFor="dl-internal" hint="Never shown to the family">
            <Textarea
              id="dl-internal"
              rows={2}
              maxLength={2000}
              value={v.internal}
              onChange={(e) => set("internal", e.target.value)}
            />
          </Field>
          <Field label="Note for the family" htmlFor="dl-client">
            <Input
              id="dl-client"
              maxLength={500}
              value={v.client}
              onChange={(e) => set("client", e.target.value)}
            />
          </Field>
          {full ? (
            <SettingSwitch
              label="The family can follow this"
              help="Shows its status, due date and your note in their gallery."
              checked={v.visible}
              onChange={(x) => set("visible", x)}
            />
          ) : null}
        </div>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button type="button" disabled={busy || !v.name.trim() || badLink} onClick={save}>
            {busy ? "Saving…" : "Save"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** Booking page: what was promised and where each piece stands. */
export function DeliverablesPanel({ orderId, full }: { orderId: string; full: boolean }) {
  const qc = useQueryClient();
  const key = ["booking", orderId, "deliverables"];
  const q = useQuery({
    queryKey: key,
    queryFn: () =>
      call(api.GET("/api/v1/bookings/{order_id}/deliverables", { params: { path: { order_id: orderId } } })),
  });
  const [editing, setEditing] = useState<Deliverable | "new" | null>(null);
  const refresh = () => void qc.invalidateQueries({ queryKey: key });

  async function fromQuote() {
    try {
      const list = await call(
        api.POST("/api/v1/bookings/{order_id}/deliverables/from-quotation", {
          params: { path: { order_id: orderId } },
        }),
      );
      qc.setQueryData(key, list);
      toast.success("Added from the quotation");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't read the quotation.");
    }
  }

  return (
    <Panel className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-subsection text-ink font-semibold">Deliverables</h3>
          <p className="text-ink-soft text-sm">
            What you promised, who&apos;s on it and when it&apos;s due.{" "}
            <Link href="/deliverables" className="text-burgundy hover:underline">
              All bookings
            </Link>
          </p>
        </div>
        {full ? (
          <div className="flex gap-2">
            <Button size="sm" variant="ghost" onClick={fromQuote}>
              Add from quotation
            </Button>
            <Button size="sm" variant="outline" onClick={() => setEditing("new")}>
              <Plus data-icon="inline-start" aria-hidden /> Add
            </Button>
          </div>
        ) : null}
      </div>
      {q.data?.length ? (
        <ul className="divide-line divide-y">
          {q.data.map((d) => (
            <li key={d.id}>
              <button
                type="button"
                onClick={() => setEditing(d)}
                className="hover:bg-surface-sunken flex w-full flex-wrap items-center justify-between gap-2 rounded-md px-2 py-2.5 text-left"
              >
                <span className="flex min-w-0 items-center gap-2">
                  {d.client_visible ? (
                    <Eye className="text-ink-muted size-4 shrink-0" aria-label="The family can follow this" />
                  ) : (
                    <EyeOff className="text-ink-muted size-4 shrink-0" aria-label="Hidden from the family" />
                  )}
                  <span className="text-ink truncate text-sm font-medium">{d.name}</span>
                  <span className="text-ink-muted text-caption">
                    {[d.assignee_name, d.due_on ? `due ${formatDate(d.due_on)}` : null]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                </span>
                <StatusBadge d={d} />
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-ink-muted text-sm">Nothing tracked yet.</p>
      )}
      {editing ? (
        <DeliverableDialog
          key={editing === "new" ? "new" : editing.id}
          d={editing === "new" ? undefined : editing}
          orderId={orderId}
          full={full}
          onClose={() => setEditing(null)}
          onSaved={refresh}
        />
      ) : null}
    </Panel>
  );
}

/** For the family in the gallery: progress on what the studio chose to show. */
export function ClientDeliverables({ code }: { code: string }) {
  const q = useQuery({
    queryKey: ["g", code, "deliverables"],
    queryFn: () => call(api.GET("/api/v1/g/{code}/deliverables", { params: { path: { code } } })),
    retry: false,
  });
  if (!q.data?.length) return null;
  return (
    <section aria-labelledby="progress" className="mb-6 space-y-3 px-3 sm:px-0">
      <h2 id="progress" className="font-display text-2xl font-semibold">
        Your album and films
      </h2>
      <ul className="grid gap-3 sm:grid-cols-2">
        {q.data.map((d) => (
          <li
            key={d.name}
            className="space-y-1 rounded-2xl border border-[var(--g-line)] bg-[var(--g-surface)] p-4"
          >
            <div className="flex items-center justify-between gap-2">
              <p className="font-medium">{d.name}</p>
              <span
                className={cn(
                  "rounded-full px-2.5 py-0.5 text-xs font-medium",
                  d.status === "delivered" || d.status === "ready"
                    ? "bg-[var(--g-accent)] text-[var(--g-on-accent)]"
                    : "bg-[var(--g-tint)]",
                )}
              >
                {d.status_label}
              </span>
            </div>
            {d.due_on && d.status !== "delivered" ? (
              <p className="text-sm text-[var(--g-soft)]">Expected by {formatDate(d.due_on)}</p>
            ) : null}
            {d.note ? <p className="text-sm text-[var(--g-soft)]">{d.note}</p> : null}
            {d.link ? (
              <a
                href={d.link}
                target="_blank"
                rel="noopener noreferrer"
                className="text-sm underline underline-offset-4"
              >
                Open
              </a>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
