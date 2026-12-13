"use client";

import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { DateTimePicker } from "@/components/shared/date-picker";
import { Field } from "@/components/shared/form-layout";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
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
import { useCan } from "@/features/auth/me-context";
import { useMembers, type S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatDateTime, istLocalToUtc, utcToIstLocal } from "@/lib/format";
import { cn } from "@/lib/utils";

import { useDeleteTask, useSaveTask, useTasks, type TaskFilter } from "./api";

type Task = S["TaskOut"];

function TaskForm({
  task,
  clientId,
  orderId,
  onDone,
}: {
  task?: Task;
  clientId?: string;
  orderId?: string;
  onDone: () => void;
}) {
  const save = useSaveTask();
  const members = useMembers();
  const [title, setTitle] = useState(task?.title ?? "");
  const [notes, setNotes] = useState(task?.notes ?? "");
  const [due, setDue] = useState(utcToIstLocal(task?.due_at));
  const [remind, setRemind] = useState(task?.remind ?? true);
  const [assignee, setAssignee] = useState(task?.assignees[0]?.membership_id ?? "");
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await save.mutateAsync({
        id: task?.id,
        body: {
          title: title.trim(),
          notes: notes.trim() || null,
          due_at: istLocalToUtc(due),
          remind: Boolean(due) && remind,
          done: task?.done ?? false,
          client_id: task?.client_id ?? clientId ?? null,
          order_id: task?.order_id ?? orderId ?? null,
          assignee_membership_ids: assignee ? [assignee] : [],
          priority: task?.priority ?? "normal",
        },
      });
      toast.success(task ? "Task saved" : "Task added");
      onDone();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? (Object.values(err.fieldErrors())[0] ?? err.message)
          : "Couldn't save the task.",
      );
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <Field label="What needs doing" required htmlFor="task-title">
        <Input
          id="task-title"
          required
          autoFocus
          maxLength={200}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="e.g. Call the family about the album design"
        />
      </Field>
      <Field label="Notes" htmlFor="task-notes">
        <Textarea id="task-notes" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Due (IST)" htmlFor="task-due">
          <DateTimePicker id="task-due" value={due} onChange={setDue} timeLabel="Due time (IST)" />
        </Field>
        <Field label="Assign to" htmlFor="task-assignee">
          <NativeSelect id="task-assignee" value={assignee} onChange={(e) => setAssignee(e.target.value)}>
            <option value="">Nobody</option>
            {(members.data ?? []).map((m) => (
              <option key={m.id} value={m.id}>
                {m.full_name ?? m.email ?? m.phone}
              </option>
            ))}
          </NativeSelect>
        </Field>
      </div>
      <label className={cn("flex items-center gap-2 text-sm", due ? "text-ink" : "text-ink-muted")}>
        <Checkbox checked={remind} disabled={!due} onCheckedChange={(v) => setRemind(Boolean(v))} />
        Remind me when it&apos;s due
      </label>
      {error ? (
        <p role="alert" className="text-danger text-sm">
          {error}
        </p>
      ) : null}
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          Cancel
        </Button>
        <Button type="submit" state={save.status} disabled={save.isPending || !title.trim()}>
          {save.isPending ? "Saving…" : task ? "Save task" : "Add task"}
        </Button>
      </DialogFooter>
    </form>
  );
}

export function TaskDialog({
  open,
  onOpenChange,
  task,
  clientId,
  orderId,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  task?: Task;
  clientId?: string;
  orderId?: string;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{task ? "Edit task" : "New task"}</DialogTitle>
          <DialogDescription>
            Reminders arrive in the notifications bell when the task is due.
          </DialogDescription>
        </DialogHeader>
        {open ? (
          <TaskForm task={task} clientId={clientId} orderId={orderId} onDone={() => onOpenChange(false)} />
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

/**
 * Task list used on the Tasks page and on a client's page. On the Tasks page the "Add task" button
 * lives in the page header (`showAdd={false}` plus a `TaskDialog` there); on a client's page
 * (`compact`) the list carries its own button.
 */
export function TaskList({
  filter,
  clientId,
  compact = false,
  showAdd = true,
}: {
  filter: TaskFilter;
  clientId?: string;
  compact?: boolean;
  showAdd?: boolean;
}) {
  const can = useCan();
  const writable = can("clients.write");
  const tasks = useTasks(filter);
  const save = useSaveTask();
  const remove = useDeleteTask();
  const [dialog, setDialog] = useState<{ open: boolean; task?: Task }>({ open: false });
  const [optimistic, setOptimistic] = useState<Record<string, boolean>>({});

  async function toggle(task: Task) {
    // Strike it through at once; the server catches up, and a failure puts it back.
    setOptimistic((o) => ({ ...o, [task.id]: !task.done }));
    try {
      await save.mutateAsync({
        id: task.id,
        body: {
          title: task.title,
          notes: task.notes,
          due_at: task.due_at,
          remind: task.remind,
          done: !task.done,
          client_id: task.client_id,
          order_id: task.order_id,
          assignee_membership_ids: task.assignees.map((a) => a.membership_id),
          priority: task.priority,
        },
      });
    } catch (e) {
      setOptimistic((o) => {
        const next = { ...o };
        delete next[task.id];
        return next;
      });
      showError(e, "Couldn't update the task.");
    }
  }
  async function destroy(task: Task) {
    try {
      await remove.mutateAsync(task.id);
      toast.success("Task deleted");
    } catch (e) {
      showError(e, "Couldn't delete the task.");
    }
  }

  return (
    <div className="space-y-4">
      {writable && showAdd ? (
        <div className="flex justify-end">
          <Button variant={compact ? "outline" : "default"} onClick={() => setDialog({ open: true })}>
            Add task
          </Button>
        </div>
      ) : null}
      {tasks.isPending ? <RowsSkeleton rows={3} /> : null}
      {tasks.isError ? <ErrorState error={tasks.error} onRetry={() => tasks.refetch()} /> : null}
      {tasks.data?.length === 0 ? (
        <EmptyState
          tone="info"
          title="No tasks"
          body={
            compact
              ? "Add follow-ups for this client, like sending the album proof."
              : "Add follow-ups and reminders. Overdue tasks show up here first."
          }
        />
      ) : null}
      {tasks.data && tasks.data.length > 0 ? (
        <Panel flush>
          <ul className="divide-line divide-y">
            {tasks.data.map((t) => (
              <li key={t.id} className="flex items-start gap-3 px-4 py-3">
                <Checkbox
                  className="mt-1 shrink-0"
                  checked={optimistic[t.id] ?? t.done}
                  disabled={!writable}
                  aria-label={`Mark "${t.title}" ${t.done ? "not done" : "done"}`}
                  onCheckedChange={() => toggle(t)}
                />
                <div className="min-w-0 flex-1 space-y-1">
                  <p
                    data-done={(optimistic[t.id] ?? t.done) || undefined}
                    className="strike-done text-ink data-done:text-ink-muted w-fit font-medium transition-colors duration-300"
                  >
                    {t.title}
                  </p>
                  <div className="text-ink-soft flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
                    {t.due_at ? (
                      t.overdue && !t.done ? (
                        <Badge variant="danger">
                          Overdue: <span className="text-sm tabular-nums">{formatDateTime(t.due_at)}</span>
                        </Badge>
                      ) : (
                        <span>
                          Due{" "}
                          <span className="text-ink text-base tabular-nums">{formatDateTime(t.due_at)}</span>
                        </span>
                      )
                    ) : (
                      <span className="text-ink-muted">No due date</span>
                    )}
                    {!compact && t.client_id ? (
                      <Link
                        className="hover:text-ink underline underline-offset-2"
                        href={`/clients/${t.client_id}`}
                      >
                        {t.client_name}
                      </Link>
                    ) : null}
                    {t.order_id ? (
                      <Link
                        className="hover:text-ink underline underline-offset-2"
                        href={`/bookings/${t.order_id}`}
                      >
                        {t.order_title}
                      </Link>
                    ) : null}
                  </div>
                  {t.notes ? <p className="text-ink-soft text-sm whitespace-pre-line">{t.notes}</p> : null}
                </div>
                {writable ? (
                  <RowActions
                    label={`Actions for ${t.title}`}
                    actions={[
                      { label: "Edit", onSelect: () => setDialog({ open: true, task: t }) },
                      { label: "Delete", destructive: true, onSelect: () => destroy(t) },
                    ]}
                  />
                ) : null}
              </li>
            ))}
          </ul>
        </Panel>
      ) : null}
      <TaskDialog
        open={dialog.open}
        task={dialog.task}
        clientId={clientId}
        onOpenChange={(open) => setDialog((d) => ({ ...d, open }))}
      />
    </div>
  );
}
