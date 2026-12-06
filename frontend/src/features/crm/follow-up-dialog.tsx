"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { DateTimePicker } from "@/components/shared/date-picker";
import { Field } from "@/components/shared/form-layout";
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
import { useSaveTask } from "@/features/crm/api";
import { useMembers, type S } from "@/features/studio-data";
import { NativeSelect } from "@/components/ui/native-select";
import { ApiError } from "@/lib/api/errors";

function local(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function at(daysFromToday: number, hour = 10): Date {
  const d = new Date();
  d.setDate(d.getDate() + daysFromToday);
  d.setHours(hour, 0, 0, 0);
  return d;
}

/** Schedules a follow-up on an enquiry: a task with a reminder, linked to the lead (and later the client). */
export function FollowUpDialog({
  lead,
  open,
  onOpenChange,
}: {
  lead: S["LeadOut"];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const qc = useQueryClient();
  const save = useSaveTask();
  const members = useMembers();
  const [assignee, setAssignee] = useState("");
  const [when, setWhen] = useState(() => local(at(1)));
  const [title, setTitle] = useState(`Follow up with ${lead.name}`);
  const quick: { label: string; date: Date }[] = [
    { label: "Tomorrow", date: at(1) },
    { label: "In 3 days", date: at(3) },
    { label: "Next week", date: at(7) },
  ];
  if (lead.event_date) {
    const before = new Date(`${lead.event_date}T10:00:00`);
    before.setDate(before.getDate() - 5);
    if (before > new Date()) quick.push({ label: "5 days before the event", date: before });
  }

  async function submit() {
    try {
      await save.mutateAsync({
        body: {
          title: title.trim() || `Follow up with ${lead.name}`,
          due_at: new Date(when).toISOString(),
          remind: true,
          lead_id: lead.id,
          client_id: lead.client_id ?? null,
          priority: "normal",
          assignee_membership_ids: assignee ? [assignee] : [],
          done: false,
        },
      });
      await qc.invalidateQueries({ queryKey: ["leads"] });
      toast.success("Follow-up added. You'll get a reminder.");
      onOpenChange(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't add the follow-up.");
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Follow up with {lead.name}</DialogTitle>
          <DialogDescription>
            Adds a task with a reminder. It shows in Tasks and on this enquiry.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2" role="group" aria-label="Quick dates">
            {quick.map((q) => (
              <Button
                key={q.label}
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setWhen(local(q.date))}
              >
                {q.label}
              </Button>
            ))}
          </div>
          <Field label="When" htmlFor="fu-when">
            <DateTimePicker id="fu-when" value={when} onChange={setWhen} timeLabel="Follow-up time" />
          </Field>
          {members.data?.length ? (
            <Field label="Assign follow-up to" htmlFor="fu-assignee">
              <NativeSelect id="fu-assignee" value={assignee} onChange={(e) => setAssignee(e.target.value)}>
                <option value="">Unassigned</option>
                {members.data.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.full_name ?? m.email ?? m.phone ?? m.role}
                  </option>
                ))}
              </NativeSelect>
            </Field>
          ) : null}
          <Field label="What to do" htmlFor="fu-title">
            <Input id="fu-title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
          </Field>
        </div>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button type="button" disabled={save.isPending || !when} onClick={submit}>
            {save.isPending ? "Saving…" : "Add follow-up"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
