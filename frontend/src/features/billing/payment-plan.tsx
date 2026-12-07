"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { DatePicker } from "@/components/shared/date-picker";
import { EmptyState } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatPaise, paiseToRupeesInput, rupeesToPaise } from "@/lib/format";

import { METHOD_LABELS, useRefreshBilling } from "./api";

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

/**
 * The booking's payment plan (instalments) and the payments the family reported on its link.
 * Money received fills the instalments in due order; an approved report records the payment.
 */
export function PaymentPlanSection({ booking, manage }: { booking: S["OrderOut"]; manage: boolean }) {
  const plan = usePaymentPlan(booking.id, true);
  const total = booking.total_amount_paise ?? 0;
  const [rows, setRows] = useState<Row[] | null>(null);
  const qc = useQueryClient();
  const refresh = useRefreshBilling();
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
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Couldn't save the plan."),
  });
  const review = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "approve" | "decline" }) =>
      call(
        api.POST("/api/v1/billing/orders/{order_id}/payment-reports/{report_id}", {
          params: { path: { order_id: booking.id, report_id: id } },
          body: { decision },
        }),
      ),
    onSuccess: (data, v) => {
      setPlan(data);
      refresh();
      toast.success(v.decision === "approve" ? "Payment recorded, with its receipt." : "Report declined.");
    },
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Couldn't update the report."),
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
              <li
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-5 py-3 text-sm sm:px-6"
              >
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
                </span>
                {manage ? (
                  <span className="flex gap-2">
                    <Button
                      variant="ghost"
                      disabled={review.isPending && review.variables?.id === r.id}
                      onClick={() => review.mutate({ id: r.id, decision: "decline" })}
                    >
                      Decline
                    </Button>
                    <Button
                      variant="outline"
                      disabled={review.isPending && review.variables?.id === r.id}
                      onClick={() => review.mutate({ id: r.id, decision: "approve" })}
                    >
                      Approve
                    </Button>
                  </span>
                ) : null}
              </li>
            ))}
          </ul>
        </Panel>
      ) : null}

      {editing ? (
        <Panel>
          <div className="space-y-3">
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
              <Button type="button" variant="outline" disabled={save.isPending} onClick={submit}>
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
