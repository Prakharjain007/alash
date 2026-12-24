"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BellRing, ListOrdered, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { SettingSwitch } from "@/components/shared/setting-row";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { LimitMeter } from "@/features/subscription/plan-lock";
import { showError } from "@/lib/notify";

import { usePlanPresets } from "./payment-plan";
import { ANCHOR_LABELS, presetSplit } from "./reminder-draft";

type Preset = S["PlanPreset"];
type Part = S["PresetPart"];

const blankPart = (percent = 100): Part => ({ label: "", percent, anchor: "booking", days: 0 });

/** Saved payment plans (e.g. 30 / 40 / 30) the studio starts a booking's plan from. */
export function PlanPresets() {
  const presets = usePlanPresets();
  const qc = useQueryClient();
  const [editing, setEditing] = useState<{ index: number; preset: Preset } | null>(null);
  const save = useMutation({
    mutationFn: (list: Preset[]) =>
      call(api.PUT("/api/v1/billing/plan-presets", { body: { presets: list } })),
    onSuccess: (data) => {
      qc.setQueryData(["billing", "plan-presets"], data);
      setEditing(null);
      toast.success("Saved plans updated");
    },
    onError: (e) => showError(e, "Couldn't save the plans."),
  });
  const list = presets.data ?? [];
  const commit = () => {
    if (!editing) return;
    const total = editing.preset.parts.reduce((s, p) => s + (Number(p.percent) || 0), 0);
    if (total !== 100) {
      toast.error(`The parts add up to ${total}%. They must add up to 100%.`);
      return;
    }
    const next = [...list];
    if (editing.index < 0) next.push(editing.preset);
    else next[editing.index] = editing.preset;
    save.mutate(next);
  };
  const setPart = (n: number, patch: Partial<Part>) =>
    setEditing((e) =>
      e
        ? {
            ...e,
            preset: { ...e.preset, parts: e.preset.parts.map((p, i) => (i === n ? { ...p, ...patch } : p)) },
          }
        : e,
    );

  return (
    <Section
      tone="gold"
      icon={ListOrdered}
      id="plan-presets"
      title="Saved payment plans"
      description="Splits you use often. On a booking, pick one and its dates are worked out from the function dates."
      actions={
        editing || list.length >= 10 ? null : (
          <Button
            variant="outline"
            onClick={() =>
              setEditing({
                index: -1,
                preset: {
                  name: "",
                  parts: [
                    { label: "Advance", percent: 30, anchor: "booking", days: 0 },
                    { label: "Before the wedding", percent: 40, anchor: "before_first", days: 7 },
                    { label: "On delivery", percent: 30, anchor: "delivery", days: 0 },
                  ],
                },
              })
            }
          >
            <Plus aria-hidden /> Add a plan
          </Button>
        )
      }
    >
      {presets.isPending ? <RowsSkeleton rows={2} /> : null}
      {presets.isError ? <ErrorState error={presets.error} onRetry={() => presets.refetch()} /> : null}
      {presets.data && !list.length && !editing ? (
        <EmptyState
          tone="gold"
          title="No saved plans yet"
          body="Save a split like 30% on booking, 40% a week before, 30% on delivery, and use it on any booking."
        />
      ) : null}
      {list.length ? (
        <Panel flush>
          <ul className="divide-line divide-y">
            {list.map((p, i) => (
              <li key={p.id ?? i} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <div className="min-w-0 space-y-0.5">
                  <p className="text-ink flex items-center gap-2 text-sm font-semibold">
                    {p.name} <Badge variant="neutral">{presetSplit(p.parts)}</Badge>
                  </p>
                  <p className="text-ink-soft text-caption">
                    {p.parts
                      .map((part) =>
                        part.anchor === "delivery" || (part.anchor === "booking" && !part.days)
                          ? `${part.label} ${part.percent}% (${part.anchor === "delivery" ? "on delivery" : "on booking"})`
                          : `${part.label} ${part.percent}% (${ANCHOR_LABELS[part.anchor].toLowerCase()}: ${part.days})`,
                      )
                      .join(" · ")}
                  </p>
                </div>
                <span className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    aria-label={`Edit ${p.name}`}
                    state={save.status}
                    disabled={save.isPending}
                    onClick={() => setEditing({ index: i, preset: p })}
                  >
                    Edit
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-label={`Delete ${p.name}`}
                    state={save.status}
                    disabled={save.isPending}
                    onClick={() => save.mutate(list.filter((_, j) => j !== i))}
                  >
                    <Trash2 aria-hidden />
                  </Button>
                </span>
              </li>
            ))}
          </ul>
        </Panel>
      ) : null}
      {editing ? (
        <Panel>
          <div className="space-y-4">
            <div className="max-w-sm space-y-1.5">
              <label htmlFor="preset-name" className="text-ink block text-sm font-medium">
                Plan name
              </label>
              <Input
                id="preset-name"
                maxLength={60}
                placeholder="e.g. Standard wedding"
                value={editing.preset.name}
                onChange={(e) =>
                  setEditing({ ...editing, preset: { ...editing.preset, name: e.target.value } })
                }
              />
            </div>
            {editing.preset.parts.map((part, n) => (
              <div key={n} className="grid gap-2 sm:grid-cols-[1fr_6rem_15rem_6rem_auto] sm:items-center">
                <Input
                  aria-label={`Part ${n + 1} name`}
                  placeholder="e.g. Advance"
                  maxLength={80}
                  value={part.label}
                  onChange={(e) => setPart(n, { label: e.target.value })}
                />
                <Input
                  aria-label={`Part ${n + 1} percent`}
                  inputMode="numeric"
                  className="tabular-nums"
                  value={String(part.percent)}
                  onChange={(e) => setPart(n, { percent: Number(e.target.value.replace(/\D/g, "")) || 0 })}
                />
                <NativeSelect
                  aria-label={`Part ${n + 1} due`}
                  value={part.anchor}
                  onChange={(e) => setPart(n, { anchor: e.target.value as Part["anchor"] })}
                >
                  {Object.entries(ANCHOR_LABELS).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </NativeSelect>
                <Input
                  aria-label={`Part ${n + 1} days`}
                  inputMode="numeric"
                  className="tabular-nums"
                  disabled={part.anchor === "delivery"}
                  value={part.anchor === "delivery" ? "" : String(part.days ?? 0)}
                  onChange={(e) => setPart(n, { days: Number(e.target.value.replace(/\D/g, "")) || 0 })}
                />
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove part ${n + 1}`}
                  disabled={editing.preset.parts.length <= 1}
                  onClick={() =>
                    setEditing({
                      ...editing,
                      preset: { ...editing.preset, parts: editing.preset.parts.filter((_, i) => i !== n) },
                    })
                  }
                >
                  <Trash2 aria-hidden />
                </Button>
              </div>
            ))}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Button
                variant="ghost"
                disabled={editing.preset.parts.length >= 12}
                onClick={() =>
                  setEditing({
                    ...editing,
                    preset: { ...editing.preset, parts: [...editing.preset.parts, blankPart(0)] },
                  })
                }
              >
                <Plus aria-hidden /> Add a part
              </Button>
              <span className="text-ink-soft text-sm tabular-nums">
                Adds up to{" "}
                <span className="text-ink font-semibold">
                  {editing.preset.parts.reduce((s, p) => s + (Number(p.percent) || 0), 0)}%
                </span>
              </span>
            </div>
            <div className="flex justify-end gap-2">
              <Button
                variant="ghost"
                state={save.status}
                disabled={save.isPending}
                onClick={() => setEditing(null)}
              >
                Cancel
              </Button>
              <Button
                state={save.status}
                disabled={save.isPending || !editing.preset.name.trim()}
                onClick={commit}
              >
                {save.isPending ? "Saving…" : "Save plan"}
              </Button>
            </div>
          </div>
        </Panel>
      ) : null}
    </Section>
  );
}

const OFFSET_CHOICES = [-7, -3, -1, 0, 1, 3, 7];
const offsetLabel = (d: number) =>
  d === 0
    ? "On the due day"
    : d < 0
      ? `${-d} day${d === -1 ? "" : "s"} before`
      : `${d} day${d === 1 ? "" : "s"} after`;

/** When unpaid instalments get a reminder, and whether they also go out on their own. */
export function ReminderRuleSettings() {
  const qc = useQueryClient();
  const rule = useQuery({
    queryKey: ["billing", "reminder-rule"],
    queryFn: () => call(api.GET("/api/v1/billing/payment-reminder-rule")),
  });
  const save = useMutation({
    mutationFn: (body: S["ReminderRule"]) => call(api.PUT("/api/v1/billing/payment-reminder-rule", { body })),
    onSuccess: (data) => {
      qc.setQueryData(["billing", "reminder-rule"], data);
      toast.success("Reminder rule saved");
    },
    onError: (e) => showError(e, "Couldn't save the rule."),
  });
  const r = rule.data;
  const offsets = r?.offsets ?? [];
  const put = (patch: Partial<S["ReminderRule"]>) =>
    r &&
    save.mutate({
      enabled: r.enabled,
      offsets,
      weekly_after: r.weekly_after,
      auto_send: r.auto_send,
      ...patch,
    });
  const toggleOffset = (d: number) => {
    if (!r) return;
    const has = offsets.includes(d);
    if (has && offsets.length <= 1) return;
    put({ offsets: has ? offsets.filter((o) => o !== d) : [...offsets, d].sort((a, b) => a - b) });
  };

  return (
    <Section
      tone="gold"
      icon={BellRing}
      id="payment-reminders"
      title="Payment reminders"
      description="Reminders for instalments that aren't paid yet. Each one is a ready WhatsApp message on the booking; they stop once it's paid."
    >
      <Panel>
        {rule.isPending ? <RowsSkeleton rows={2} /> : null}
        {rule.isError ? <ErrorState error={rule.error} onRetry={() => rule.refetch()} /> : null}
        {r ? (
          <div className="space-y-5">
            <SettingSwitch
              label="Make payment reminders"
              help="They appear on the booking's Money tab, ready to send from your own WhatsApp at no cost."
              checked={r.enabled}
              disabled={save.isPending}
              onChange={(v) => put({ enabled: v })}
            />
            {r.enabled ? (
              <>
                <fieldset className="space-y-2">
                  <legend className="text-ink text-sm font-medium">When</legend>
                  <div className="flex flex-wrap gap-2">
                    {OFFSET_CHOICES.map((d) => {
                      const on = offsets.includes(d);
                      return (
                        <Button
                          key={d}
                          size="sm"
                          variant={on ? "default" : "outline"}
                          aria-pressed={on}
                          state={save.status}
                          disabled={save.isPending}
                          onClick={() => toggleOffset(d)}
                        >
                          {offsetLabel(d)}
                        </Button>
                      );
                    })}
                  </div>
                </fieldset>
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <label htmlFor="weekly-after" className="text-ink font-medium">
                    Then every week, up to
                  </label>
                  <NativeSelect
                    id="weekly-after"
                    className="w-auto"
                    value={String(r.weekly_after)}
                    disabled={save.isPending}
                    onChange={(e) => put({ weekly_after: Number(e.target.value) })}
                  >
                    {[0, 1, 2, 3, 4].map((n) => (
                      <option key={n} value={n}>
                        {n === 0 ? "no more" : `${n} more`}
                      </option>
                    ))}
                  </NativeSelect>
                </div>
                {r.auto_cap > 0 ? (
                  <>
                    <SettingSwitch
                      label="Also send them automatically"
                      help={
                        <>
                          Sent as a WhatsApp business message, which has a fee.{" "}
                          <span className="text-ink font-semibold tabular-nums">
                            {r.auto_used} of {r.auto_cap}
                          </span>{" "}
                          used this month.
                          {r.whatsapp_ready ? "" : " WhatsApp sending is switched off right now."}
                        </>
                      }
                      checked={r.auto_send}
                      disabled={save.isPending}
                      onChange={(v) => put({ auto_send: v })}
                    />
                    <LimitMeter limit="auto_payment_reminders_per_month" />
                  </>
                ) : (
                  <p className="text-ink-muted text-caption">
                    Automatic sending isn&apos;t included in your plan; send the ready messages yourself.
                  </p>
                )}
              </>
            ) : null}
          </div>
        ) : null}
      </Panel>
    </Section>
  );
}
