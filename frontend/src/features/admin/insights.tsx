"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { TrendChart } from "@/components/shared/charts";
import { BarChart3, Bot, Layers, LifeBuoy, TrendingDown, TrendingUp } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { Field } from "@/components/shared/form-layout";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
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
import { NativeSelect } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import { TOPIC_LABELS } from "@/features/help/faq";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate, formatPaise } from "@/lib/format";
import { showError } from "@/lib/notify";

export const insightsKey = ["admin", "insights"] as const;

export function useInsights() {
  return useQuery({ queryKey: insightsKey, queryFn: () => call(api.GET("/api/v1/admin/insights")) });
}

/** Twelve months as an interactive area chart, with the 12-month total written out beside the title. */
function MonthBars({ label, data, money }: { label: string; data: S["MonthValue"][]; money?: boolean }) {
  const total = data.reduce((sum, d) => sum + d.value, 0);
  return (
    <Panel>
      <div className="mb-2 flex items-baseline justify-between gap-3">
        <h3 className="text-subsection text-ink font-semibold">{label}</h3>
        <span className="text-ink text-sm font-semibold tabular-nums">
          {money ? formatPaise(total) : total} in 12 months
        </span>
      </div>
      <TrendChart data={data} label={label} money={money} />
    </Panel>
  );
}

function ActivityTable({ rows, label }: { rows: S["StudioActivity"][]; label: string }) {
  return (
    <Panel flush>
      <Table aria-label={label}>
        <TableHeader>
          <TableRow>
            <TableHead>Studio</TableHead>
            <TableHead>Plan</TableHead>
            <TableHead className="text-right">Actions</TableHead>
            <TableHead className="text-right">Bookings</TableHead>
            <TableHead className="text-right">Photos</TableHead>
            <TableHead className="text-right">AI asks</TableHead>
            <TableHead>Last active</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={r.id}>
              <TableCell>
                <span className="text-ink block font-medium">{r.name}</span>
                <span className="text-ink-muted text-caption">Joined {formatDate(r.signed_up_at)}</span>
              </TableCell>
              <TableCell className="whitespace-nowrap">
                {r.plan} <span className="text-ink-muted text-caption">· {r.status}</span>
              </TableCell>
              <TableCell className="text-right tabular-nums">{r.actions_30d}</TableCell>
              <TableCell className="text-right tabular-nums">{r.bookings_30d}</TableCell>
              <TableCell className="text-right tabular-nums">{r.photos_30d}</TableCell>
              <TableCell className="text-right tabular-nums">{r.assistant_30d}</TableCell>
              <TableCell className="whitespace-nowrap">
                {r.last_active_at ? (
                  formatDate(r.last_active_at)
                ) : (
                  <span className="text-ink-muted">Never</span>
                )}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Panel>
  );
}

/** Revenue and signups by month, plan mix, AI usage, and the most and least active studios. */
export function BusinessInsights() {
  const q = useInsights();
  if (q.isPending) return <RowsSkeleton rows={4} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const d = q.data;
  return (
    <>
      <Section
        icon={BarChart3}
        tone="gold"
        id="ad-growth"
        title="Revenue and growth"
        description={`All-time revenue after refunds: ${formatPaise(d.revenue_total_paise)}.`}
      >
        <div className="grid gap-4 lg:grid-cols-2">
          <MonthBars label="Revenue by month" data={d.revenue_by_month} money />
          <MonthBars label="New studios by month" data={d.signups_by_month} />
        </div>
      </Section>

      <Section
        icon={Layers}
        tone="brand"
        id="ad-plans"
        title="Plans"
        description="How many studios are on each plan."
      >
        <Panel flush>
          <Table aria-label="Studios by plan">
            <TableHeader>
              <TableRow>
                <TableHead>Plan</TableHead>
                <TableHead className="text-right">Price</TableHead>
                <TableHead className="text-right">Paying</TableHead>
                <TableHead className="text-right">On trial</TableHead>
                <TableHead className="text-right">Payment due</TableHead>
                <TableHead className="text-right">Cancelled</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {d.plans.map((p) => (
                <TableRow key={p.code}>
                  <TableCell className="text-ink font-medium">{p.name}</TableCell>
                  <TableCell className="text-right whitespace-nowrap tabular-nums">
                    {p.price_paise == null ? "Not set" : `${formatPaise(p.price_paise)} / ${p.interval}`}
                  </TableCell>
                  <TableCell className="text-right font-semibold tabular-nums">{p.active}</TableCell>
                  <TableCell className="text-right tabular-nums">{p.trialing}</TableCell>
                  <TableCell className="text-right tabular-nums">{p.past_due}</TableCell>
                  <TableCell className="text-right tabular-nums">{p.cancelled}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Panel>
      </Section>

      <Section icon={Bot} tone="peacock" id="ad-ai" title="AI usage, 30 days">
        <StatGroup>
          <Stat label="Assistant questions" value={d.ai.assistant_questions_30d} accent="info" />
          <Stat label="Faces indexed" value={d.ai.faces_indexed_30d} accent="peacock" />
          <Stat label="Guests matched" value={d.ai.guests_matched_30d} accent="peacock" />
          <Stat label="AI credits left" value={d.ai.ai_credits_left} hint="Across every studio" />
        </StatGroup>
      </Section>

      <Section
        icon={TrendingUp}
        tone="success"
        id="ad-top"
        title="Most active studios"
        description="Work done in the app in the last 30 days."
      >
        {d.top_studios.length ? (
          <ActivityTable rows={d.top_studios} label="Most active studios" />
        ) : (
          <EmptyState
            tone="success"
            icon={TrendingUp}
            title="No studios yet"
            body="Studios appear here once they sign up."
          />
        )}
      </Section>

      <Section
        icon={TrendingDown}
        tone="warning"
        id="ad-least"
        title="Least active studios"
        description="At least two weeks old and doing the least. Reach out before their renewal."
      >
        {d.least_active.length ? (
          <ActivityTable rows={d.least_active} label="Least active studios" />
        ) : (
          <EmptyState
            tone="success"
            icon={TrendingDown}
            title="No studio to worry about"
            body="Studios show here once they're two weeks old and quiet."
          />
        )}
      </Section>
    </>
  );
}

const STATUS_VARIANT = { open: "warning", answered: "success", closed: "neutral" } as const;

/** Questions studios sent from Help & FAQ; answering alerts the studio in the app and by email. */
export function SupportInbox() {
  const qc = useQueryClient();
  const [show, setShow] = useState<"open" | "answered" | "closed" | "">("open");
  const [replying, setReplying] = useState<S["AdminQuestion"] | null>(null);
  const [answer, setAnswer] = useState("");
  const list = useQuery({
    queryKey: ["admin", "support", show],
    queryFn: () =>
      call(api.GET("/api/v1/admin/support", { params: { query: show ? { status: show } : {} } })),
  });
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["admin", "support"] });
    void qc.invalidateQueries({ queryKey: insightsKey });
  };
  const send = useMutation({
    mutationFn: (v: { id: string; answer: string }) =>
      call(
        api.POST("/api/v1/admin/support/{question_id}/answer", {
          params: { path: { question_id: v.id } },
          body: { answer: v.answer },
        }),
      ),
    onSuccess: () => {
      refresh();
      setReplying(null);
      setAnswer("");
      toast.success("Answer sent", { description: "The studio sees it in Help & FAQ and gets an email." });
    },
    onError: (e) => showError(e, "Couldn't send the answer."),
  });
  const close = useMutation({
    mutationFn: (id: string) =>
      call(
        api.PATCH("/api/v1/admin/support/{question_id}", {
          params: { path: { question_id: id } },
          body: { status: "closed" },
        }),
      ),
    onSuccess: refresh,
    onError: (e) => showError(e, "Couldn't close it."),
  });

  return (
    <Section
      icon={LifeBuoy}
      tone="info"
      title="Questions from studios"
      description="Sent from Help & FAQ when the answers there weren't enough."
      actions={
        <div className="w-44">
          <NativeSelect
            aria-label="Show questions"
            value={show}
            onChange={(e) => setShow(e.target.value as typeof show)}
          >
            <option value="open">Waiting for an answer</option>
            <option value="answered">Answered</option>
            <option value="closed">Closed</option>
            <option value="">All</option>
          </NativeSelect>
        </div>
      }
    >
      {list.isPending ? (
        <RowsSkeleton rows={3} />
      ) : list.isError ? (
        <ErrorState error={list.error} onRetry={() => list.refetch()} />
      ) : list.data.length === 0 ? (
        <EmptyState
          tone="info"
          icon={LifeBuoy}
          title="Nothing waiting"
          body="New questions from studios land here."
        />
      ) : (
        <Panel flush>
          <ul className="divide-line divide-y">
            {list.data.map((q) => (
              <li key={q.id} className="space-y-2 px-5 py-4">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant={STATUS_VARIANT[q.status]}>
                    {q.status === "open" ? "Waiting" : q.status}
                  </Badge>
                  <span className="text-ink text-sm font-semibold">{q.studio_name}</span>
                  <span className="text-ink-muted text-caption">
                    {q.asked_by_name ?? q.asked_by_email ?? "A member"} · {TOPIC_LABELS[q.topic]} ·{" "}
                    {formatDate(q.created_at)}
                    {q.page ? ` · from ${q.page}` : ""}
                  </span>
                </div>
                <p className="text-ink text-sm whitespace-pre-line">{q.question}</p>
                {q.answer ? (
                  <p className="text-ink-soft bg-surface-sunken rounded-lg px-3 py-2 text-sm whitespace-pre-line">
                    {q.answer}
                  </p>
                ) : null}
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant={q.status === "open" ? "default" : "outline"}
                    onClick={() => {
                      setReplying(q);
                      setAnswer(q.answer ?? "");
                    }}
                  >
                    {q.answer ? "Edit answer" : "Answer"}
                  </Button>
                  {q.status !== "closed" ? (
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={close.isPending}
                      onClick={() => close.mutate(q.id)}
                    >
                      Close
                    </Button>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        </Panel>
      )}

      <Dialog open={replying !== null} onOpenChange={(open) => (open ? null : setReplying(null))}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Answer {replying?.studio_name}</DialogTitle>
            <DialogDescription className="whitespace-pre-line">{replying?.question}</DialogDescription>
          </DialogHeader>
          <Field label="Answer" htmlFor="support-answer">
            <Textarea
              id="support-answer"
              rows={6}
              maxLength={4000}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
            />
          </Field>
          <DialogFooter>
            <Button variant="outline" onClick={() => setReplying(null)}>
              Cancel
            </Button>
            <Button
              state={send.status === "idle" ? undefined : send.status}
              disabled={answer.trim().length < 2 || send.isPending}
              onClick={() => replying && send.mutate({ id: replying.id, answer: answer.trim() })}
            >
              Send answer
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Section>
  );
}
