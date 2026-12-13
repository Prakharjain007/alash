"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BellRing, CalendarClock, MessageCircle, Plus, Sparkles, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { DatePicker } from "@/components/shared/date-picker";
import { EmptyState } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { useStudio, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatDate, formatPaise, paiseToRupeesInput, rupeesToPaise } from "@/lib/format";

import { METHOD_LABELS, useRefreshBilling } from "./api";
import { presetSplit, reminderHref, reminderMessage } from "./reminder-draft";

type Plan = S["PaymentPlanOut"];
type Row = { key: string; label: string; due_on: string | null; amount: string };

export const PLAN_STATUS: Record<
  S["PlanItemOut"]["status"],
  { label: string; variant: "success" | "warning" | "danger" | "neutral" }
> = {
  paid: { label: "Paid", variant: "success" },
  part_paid: { label: "Part paid", variant: "warning" },
  due: { label: "Due", variant: "neutral" },
  overdue: { label: "Overdue", variant: "danger" },
};

/** What an instalment's badge says: part-paid and overdue ones show the money involved. */
export function planBadgeLabel(i: S["PlanItemOut"]): string {
  if (i.status === "part_paid") return `${formatPaise(i.paid_paise)} paid`;
  if (i.status === "overdue" && i.paid_paise > 0)
    return `${formatPaise(i.amount_paise - i.paid_paise)} overdue`;
  return PLAN_STATUS[i.status].label;
}

const newKey = () => Math.random().toString(36).slice(2, 10);

export function usePaymentPlan(orderId: string, enabled: boolean) {
  return useQuery({
    queryKey: ["billing", "plan", orderId],
    queryFn: () =>
      call(
        api.GET("/api/v1/billing/orders/{order_id}/payment-plan", {
          params: { path: { order_id: orderId } },
        }),
      ),
    enabled,
  });
}

/** Splits the booking total into the usual three parts, as a starting point the studio edits. */
function starter(total: number): Row[] {
  const advance = Math.round((total * 0.3) / 100) * 100;
  const before = Math.round((total * 0.5) / 100) * 100;
  return [
    { key: newKey(), label: "Advance", due_on: null, amount: paiseToRupeesInput(advance) },
    { key: newKey(), label: "Before the wedding", due_on: null, amount: paiseToRupeesInput(before) },
    {
      key: newKey(),
      label: "On delivery",
      due_on: null,
      amount: paiseToRupeesInput(total - advance - before),
    },
  ];
}

export function usePlanPresets(enabled = true) {
  return useQuery({
    queryKey: ["billing", "plan-presets"],
    queryFn: () => call(api.GET("/api/v1/billing/plan-presets")),
    enabled,
  });
}

/**
 * Reminders the studio's rule made for this booking's unpaid instalments. Each ready one opens as a
 * draft on the studio's own WhatsApp (free); sending it marks it sent here.
 */
function PlanReminders({
  orderId,
  reminders,
  manage,
}: {
  orderId: string;
  reminders: S["PaymentReminderOut"][];
  manage: boolean;
}) {
  const studio = useStudio().data;
  const qc = useQueryClient();
  const mark = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "sent" | "dismiss" }) =>
      call(
        api.POST("/api/v1/billing/payment-reminders/{reminder_id}/{action}", {
          params: { path: { reminder_id: id, action } },
        }),
      ),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["billing", "plan", orderId] }),
    onError: (e) => showError(e, "Couldn't update the reminder."),
  });
  const ready = reminders.filter((r) => r.status === "ready");
  const sent = reminders.filter((r) => r.status === "sent" || r.status === "auto_sent");
  if (!ready.length && !sent.length) return null;
  return (
    <Panel flush>
      <div className="border-line border-b px-5 py-3 sm:px-6">
        <h3 className="text-subsection text-ink flex items-center gap-2 font-semibold">
          <BellRing className="text-rani size-4" aria-hidden /> Payment reminders
        </h3>
        <p className="text-ink-soft text-caption">
          {ready.length
            ? "Ready to send from your WhatsApp, with the amount due, the UPI link and the family's booking link."
            : "Reminders stop on their own once an instalment is paid."}
        </p>
      </div>
      {ready.length ? (
        <ul className="divide-line divide-y" aria-label="Reminders ready to send">
          {ready.map((r) => {
            const message = reminderMessage(studio?.message_templates, studio?.name, r);
            return (
              <li
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-5 py-3 text-sm sm:px-6"
              >
                <span className="text-ink min-w-0">
                  <span className="font-medium">{r.plan_label}</span>
                  <span className="text-ink-soft">
                    {" "}
                    {r.when.toLowerCase()}
                    {r.due_on ? ` (due ${formatDate(r.due_on)})` : ""},{" "}
                  </span>
                  <span className="font-semibold tabular-nums">{formatPaise(r.amount_paise)}</span>
                  {r.phone ? null : (
                    <span className="text-warning text-caption block">
                      No phone number on the client: choose the chat in WhatsApp.
                    </span>
                  )}
                </span>
                {manage ? (
                  <span className="flex gap-2">
                    <Button
                      variant="ghost"
                      state={mark.status}
                      disabled={mark.isPending && mark.variables?.id === r.id}
                      onClick={() => mark.mutate({ id: r.id, action: "dismiss" })}
                    >
                      Skip
                    </Button>
                    <a
                      href={reminderHref(r, message)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className={buttonVariants({ variant: "outline" })}
                      onClick={() => mark.mutate({ id: r.id, action: "sent" })}
                    >
                      <MessageCircle className="text-success size-4" aria-hidden /> Send on WhatsApp
                    </a>
                  </span>
                ) : null}
              </li>
            );
          })}
        </ul>
      ) : null}
      {sent.length ? (
        <p className="text-ink-muted text-caption border-line border-t px-5 py-3 sm:px-6">
          Sent:{" "}
          {sent
            .slice(0, 4)
            .map(
              (r) =>
                `${r.plan_label} on ${formatDate(r.sent_at?.slice(0, 10))}${r.status === "auto_sent" ? " (automatic)" : ""}`,
            )
            .join("; ")}
        </p>
      ) : null}
    </Panel>
  );
}

type Review = { amount: string; paid_on: string | null; reference: string; payer: string };

/**
 * One "I've paid" report. Approving opens a short check form with the family's figures (or what
 * Read with AI drafted from the screenshot); what the studio confirms there is what gets recorded.
 */
function ReportRow({
  orderId,
  report: r,
  manage,
  onPlan,
}: {
  orderId: string;
  report: S["PaymentReportOut"];
  manage: boolean;
  onPlan: (data: Plan) => void;
}) {
  const refresh = useRefreshBilling();
  const [form, setForm] = useState<Review | null>(null);
  const [questions, setQuestions] = useState<string[]>([]);
  const review = useMutation({
    mutationFn: (body: S["ReviewPaymentReport"]) =>
      call(
        api.POST("/api/v1/billing/orders/{order_id}/payment-reports/{report_id}", {
          params: { path: { order_id: orderId, report_id: r.id } },
          body,
        }),
      ),
    onSuccess: (data, v) => {
      onPlan(data);
      refresh();
      setForm(null);
      toast.success(v.decision === "approve" ? "Payment recorded, with its receipt." : "Report declined.");
    },
    onError: (e) => showError(e, "Couldn't update the report."),
  });
  const read = useMutation({
    mutationFn: () =>
      call(
        api.POST("/api/v1/billing/orders/{order_id}/payment-reports/{report_id}/read", {
          params: { path: { order_id: orderId, report_id: r.id } },
        }),
      ),
    onSuccess: (data) => {
      const d = data.payment;
      setForm((f) => {
        const base = f ?? open();
        return {
          ...base,
          amount: d?.amount_rupees ? String(d.amount_rupees) : base.amount,
          paid_on: d?.paid_on ?? base.paid_on,
          reference: d?.reference ?? base.reference,
          payer: d?.payer_name ?? base.payer,
        };
      });
      setQuestions(data.questions ?? []);
      toast.success("Read from the screenshot. Check the figures before you approve.");
    },
    onError: (e) => showError(e, "Couldn't read the screenshot."),
  });
  const open = (): Review => ({
    amount: paiseToRupeesInput(r.amount_paise),
    paid_on: r.paid_on,
    reference: r.reference ?? "",
    payer: r.name,
  });
  const approve = () => {
    if (!form) return;
    const amount = rupeesToPaise(form.amount);
    if (!amount || !form.paid_on) {
      toast.error("Enter the amount and the date paid.");
      return;
    }
    review.mutate({
      decision: "approve",
      amount_paise: amount,
      paid_on: form.paid_on,
      reference: form.reference.trim() || null,
      payer_name: form.payer.trim() || null,
    });
  };
  const busy = review.isPending || read.isPending;
  return (
    <li className="space-y-3 px-5 py-3 text-sm sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <span className="text-ink min-w-0">
          <span className="text-base font-medium tabular-nums">{formatPaise(r.amount_paise)}</span>
          <span className="text-ink-soft">
            {" "}
            by {r.name}, {METHOD_LABELS[r.method as S["PaymentMethod"]] ?? r.method} on{" "}
            {formatDate(r.paid_on)}
            {r.plan_label ? `, for ${r.plan_label}` : ""}
            {r.reference ? `, ref ${r.reference}` : ""}
          </span>
          {r.has_image ? (
            <a
              className="text-burgundy ml-2 underline-offset-4 hover:underline"
              href={`/api/v1/billing/booking-payment-reports/${r.id}/screenshot`}
              target="_blank"
              rel="noopener noreferrer"
            >
              Screenshot
            </a>
          ) : null}
          {r.duplicate ? (
            <span className="mt-1 block">
              <Badge variant="warning">Possible duplicate</Badge>{" "}
              <span className="text-ink-soft text-caption">{r.duplicate}</span>
            </span>
          ) : null}
        </span>
        {manage && !form ? (
          <span className="flex gap-2">
            <Button variant="ghost" disabled={busy} onClick={() => review.mutate({ decision: "decline" })}>
              Decline
            </Button>
            <Button variant="outline" disabled={busy} onClick={() => setForm(open())}>
              Approve
            </Button>
          </span>
        ) : null}
      </div>
      {manage && form ? (
        <div className="bg-surface-sunken space-y-3 rounded-xl p-3">
          <div className="grid gap-2 sm:grid-cols-4">
            <Input
              aria-label="Amount received"
              inputMode="decimal"
              className="tabular-nums"
              value={form.amount}
              onChange={(e) => setForm({ ...form, amount: e.target.value })}
            />
            <DatePicker
              id={`report-paid-${r.id}`}
              placeholder="Date paid"
              value={form.paid_on}
              onChange={(iso) => setForm({ ...form, paid_on: iso || null })}
            />
            <Input
              aria-label="Reference (UTR)"
              placeholder="UTR or reference"
              maxLength={120}
              value={form.reference}
              onChange={(e) => setForm({ ...form, reference: e.target.value })}
            />
            <Input
              aria-label="Paid by"
              placeholder="Paid by"
              maxLength={120}
              value={form.payer}
              onChange={(e) => setForm({ ...form, payer: e.target.value })}
            />
          </div>
          {questions.length ? (
            <ul className="text-warning text-caption list-disc pl-5">
              {questions.map((q) => (
                <li key={q}>{q}</li>
              ))}
            </ul>
          ) : null}
          <div className="flex flex-wrap items-center justify-between gap-2">
            {r.has_image ? (
              <Button variant="ghost" disabled={busy} onClick={() => read.mutate()}>
                <Sparkles className="text-peacock" aria-hidden />
                {read.isPending ? "Reading…" : "Read with AI"}
              </Button>
            ) : (
              <span />
            )}
            <span className="flex gap-2">
              <Button variant="ghost" disabled={busy} onClick={() => setForm(null)}>
                Cancel
              </Button>
              <Button variant="outline" disabled={busy} onClick={approve}>
                {review.isPending ? "Recording…" : "Approve and record"}
              </Button>
            </span>
          </div>
        </div>
      ) : null}
    </li>
  );
}

/**
 * The booking's payment plan (instalments) and the payments the family reported on its link.
 * Money received fills the instalments in due order; an approved report records the payment.
 */
export function PaymentPlanSection({ booking, manage }: { booking: S["OrderOut"]; manage: boolean }) {
  const plan = usePaymentPlan(booking.id, true);
  const total = booking.total_amount_paise ?? 0;
  const [rows, setRows] = useState<Row[] | null>(null);
  const qc = useQueryClient();
  const presets = usePlanPresets(manage);
  const setPlan = (data: Plan) => qc.setQueryData(["billing", "plan", booking.id], data);

  const save = useMutation({
    mutationFn: (items: S["PlanItemIn"][]) =>
      call(
        api.PUT("/api/v1/billing/orders/{order_id}/payment-plan", {
          params: { path: { order_id: booking.id } },
          body: { items },
        }),
      ),
    onSuccess: (data) => {
      setPlan(data);
      setRows(null);
      toast.success("Payment plan saved. The family sees it on their link.");
    },
    onError: (e) => showError(e, "Couldn't save the plan."),
  });
  const data = plan.data;
  const editing = rows !== null;
  const startEdit = () =>
    setRows(
      data && data.items.length
        ? data.items.map((i) => ({
            key: i.id,
            label: i.label,
            due_on: i.due_on,
            amount: paiseToRupeesInput(i.amount_paise),
          }))
        : starter(total),
    );
  const submit = () => {
    if (!rows) return;
    const items: S["PlanItemIn"][] = [];
    for (const r of rows) {
      const amount = rupeesToPaise(r.amount);
      if (!r.label.trim() || !amount) {
        toast.error("Give every instalment a name and an amount.");
        return;
      }
      items.push({ label: r.label.trim(), due_on: r.due_on, amount_paise: amount });
    }
    save.mutate(items);
  };
  const editedTotal = (rows ?? []).reduce((sum, r) => sum + (rupeesToPaise(r.amount) ?? 0), 0);
  const pending = (data?.reports ?? []).filter((r) => r.status === "pending");
  const applyPreset = useMutation({
    mutationFn: (presetId: string) =>
      call(
        api.POST("/api/v1/billing/orders/{order_id}/payment-plan/preset", {
          params: { path: { order_id: booking.id } },
          body: { preset_id: presetId },
        }),
      ),
    onSuccess: (planIn) =>
      setRows(
        planIn.items.map((i) => ({
          key: newKey(),
          label: i.label,
          due_on: i.due_on ?? null,
          amount: paiseToRupeesInput(i.amount_paise),
        })),
      ),
    onError: (e) => showError(e, "Couldn't use that saved plan."),
  });

  return (
    <Section
      tone="gold"
      icon={CalendarClock}
      id="bm-plan"
      title="Payment plan"
      description="Instalments the family sees on their booking link. Payments received fill them in date order."
      actions={
        manage && !editing ? (
          <Button variant="outline" onClick={startEdit}>
            {data?.items.length ? "Edit plan" : "Set up a plan"}
          </Button>
        ) : null
      }
    >
      {pending.length ? (
        <Panel flush>
          <div className="border-line border-b px-5 py-3 sm:px-6">
            <h3 className="text-subsection text-ink font-semibold">Reported by the family</h3>
            <p className="text-ink-soft text-caption">
              Check each one against your bank or cash, then approve it to record the payment.
            </p>
          </div>
          <ul className="divide-line divide-y">
            {pending.map((r) => (
              <ReportRow key={r.id} orderId={booking.id} report={r} manage={manage} onPlan={setPlan} />
            ))}
          </ul>
        </Panel>
      ) : null}

      {data && !editing ? (
        <PlanReminders orderId={booking.id} reminders={data.reminders ?? []} manage={manage} />
      ) : null}

      {editing ? (
        <Panel>
          <div className="space-y-3">
            {presets.data?.length ? (
              <div className="flex flex-wrap items-center gap-2">
                <label htmlFor="plan-preset" className="text-ink-soft text-sm">
                  Start from a saved plan
                </label>
                <NativeSelect
                  id="plan-preset"
                  className="w-auto"
                  value=""
                  disabled={applyPreset.isPending}
                  onChange={(e) => e.target.value && applyPreset.mutate(e.target.value)}
                >
                  <option value="">Choose…</option>
                  {presets.data.map((p) => (
                    <option key={p.id} value={p.id ?? ""}>
                      {p.name} ({presetSplit(p.parts)})
                    </option>
                  ))}
                </NativeSelect>
              </div>
            ) : null}
            {rows.map((r, n) => (
              <div key={r.key} className="grid gap-2 sm:grid-cols-[1fr_11rem_9rem_auto] sm:items-end">
                <Input
                  aria-label={`Instalment ${n + 1} name`}
                  maxLength={80}
                  placeholder="e.g. Advance"
                  value={r.label}
                  onChange={(e) =>
                    setRows(rows.map((x) => (x.key === r.key ? { ...x, label: e.target.value } : x)))
                  }
                />
                <DatePicker
                  id={`plan-due-${r.key}`}
                  placeholder="No fixed date"
                  value={r.due_on}
                  onChange={(iso) =>
                    setRows(rows.map((x) => (x.key === r.key ? { ...x, due_on: iso || null } : x)))
                  }
                />
                <Input
                  aria-label={`Instalment ${n + 1} amount`}
                  inputMode="decimal"
                  className="tabular-nums"
                  placeholder="Amount"
                  value={r.amount}
                  onChange={(e) =>
                    setRows(rows.map((x) => (x.key === r.key ? { ...x, amount: e.target.value } : x)))
                  }
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={`Remove instalment ${n + 1}`}
                  onClick={() => setRows(rows.filter((x) => x.key !== r.key))}
                >
                  <Trash2 aria-hidden />
                </Button>
              </div>
            ))}
            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <Button
                type="button"
                variant="ghost"
                disabled={rows.length >= 12}
                onClick={() => setRows([...rows, { key: newKey(), label: "", due_on: null, amount: "" }])}
              >
                <Plus aria-hidden /> Add instalment
              </Button>
              <p className={editedTotal === total ? "text-ink-soft text-sm" : "text-warning text-sm"}>
                {formatPaise(editedTotal)} of {formatPaise(total)}
                {editedTotal === total ? ", matches the total" : ""}
              </p>
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="ghost" onClick={() => setRows(null)}>
                Cancel
              </Button>
              <Button
                type="button"
                variant="outline"
                state={save.status}
                disabled={save.isPending}
                onClick={submit}
              >
                {save.isPending ? "Saving…" : "Save plan"}
              </Button>
            </div>
          </div>
        </Panel>
      ) : data && data.items.length ? (
        <Panel flush>
          <ul className="divide-line divide-y">
            {data.items.map((i) => (
              <li
                key={i.id}
                className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-5 py-3 text-sm sm:px-6"
              >
                <span className="text-ink">
                  <span className="font-medium">{i.label}</span>
                  <span className="text-ink-soft">
                    {" "}
                    {i.due_on ? `due ${formatDate(i.due_on)}` : "no fixed date"}
                  </span>
                </span>
                <span className="flex items-center gap-3">
                  <span className="text-ink text-base tabular-nums">{formatPaise(i.amount_paise)}</span>
                  <Badge variant={PLAN_STATUS[i.status].variant}>{planBadgeLabel(i)}</Badge>
                </span>
              </li>
            ))}
          </ul>
          {data.planned_paise !== data.total_paise ? (
            <p className="text-warning border-line border-t px-5 py-3 text-sm sm:px-6">
              The plan adds up to {formatPaise(data.planned_paise)}, not the booking total of{" "}
              {formatPaise(data.total_paise)}.
            </p>
          ) : null}
        </Panel>
      ) : plan.isPending ? null : (
        <EmptyState
          tone="gold"
          title="No payment plan"
          body="Split the total into instalments with due dates. The family sees them on their booking link and can tell you when they've paid."
        />
      )}
    </Section>
  );
}
