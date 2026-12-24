"use client";

import { Gauge, Gem, Receipt, Sparkles } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan, useMe } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import {
  isDismissed,
  useBuyPack,
  useCancelRenewal,
  usePlatformPayments,
  useSubscription,
} from "@/features/subscription/api";
import { AiCreditsMeter, aiCreditsKey } from "@/features/subscription/ai-credits";
import { LIMITS } from "@/features/subscription/entitlements";
import { LimitMeter } from "@/features/subscription/plan-lock";
import { ChoosePlanDialog, PlanCards } from "@/features/subscription/plan-picker";
import { showError } from "@/lib/notify";
import { formatDate, formatPaise } from "@/lib/format";

const STATUS: Record<string, string> = {
  trialing: "Free trial",
  active: "Active",
  past_due: "Payment due",
  expired: "Ended",
  cancelled: "Cancelled",
};

const STATUS_TONE: Record<string, "success" | "info" | "warning" | "danger"> = {
  trialing: "info",
  active: "success",
  past_due: "warning",
  expired: "danger",
  cancelled: "warning",
};

const KIND: Record<string, string> = {
  subscription: "Plan",
  upgrade: "Plan upgrade",
  ai_pack: "AI event pack",
};

function packPrice(p: S["PackOut"]) {
  if (p.price_paise === null) return "Price not set yet";
  return `${formatPaise(p.price_paise)} + ${formatPaise(p.gst_paise ?? 0)} GST`;
}

/** One line under the plan name: when the trial or period ends and what happens next. */
function planTiming(s: S["SubscriptionOut"]): string | null {
  if (s.status === "trialing" && s.trial_ends_at) return `Trial ends ${formatDate(s.trial_ends_at)}`;
  if (s.status === "past_due" && s.grace_ends_at) return `Pay by ${formatDate(s.grace_ends_at)}`;
  if (!s.current_period_end) return null;
  if (s.cancel_at_period_end || s.status === "cancelled") return `Ends ${formatDate(s.current_period_end)}`;
  return `Renews ${formatDate(s.current_period_end)}`;
}

export default function PlanPage() {
  const me = useMe();
  const can = useCan();
  const manage = can("studio.manage");
  const prefill = { name: me.user.full_name, email: me.user.email, contact: me.user.phone };
  const sub = useSubscription();
  const payments = usePlatformPayments(can("finance.read"));
  const buy = useBuyPack(prefill);
  const qc = useQueryClient();
  const cancel = useCancelRenewal();
  const [choosing, setChoosing] = useState<S["PlanOut"] | null>(null);
  const [confirmCancel, setConfirmCancel] = useState(false);

  if (sub.isPending) return <RowsSkeleton />;
  if (sub.isError) return <ErrorState error={sub.error} onRetry={() => sub.refetch()} />;
  const s = sub.data;
  const limit = s.plan.max_active_events;
  const timing = planTiming(s);
  const nextPlan = s.renews_with ?? s.scheduled_plan;

  return (
    <>
      <PageHeader
        title="Plan and Spotlight credits"
        description="Your plan sets how many galleries you can run and how long they stay live. AI credits turn on Spotlight for one event each."
      />

      <section aria-labelledby="current">
        <h2 id="current" className="sr-only">
          Current plan
        </h2>
        <StatGroup className="lg:grid-flow-row lg:grid-cols-3">
          <Stat
            label="Plan"
            value={s.plan.name}
            hint={
              <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
                <Badge variant={STATUS_TONE[s.status] ?? "neutral"}>{STATUS[s.status] ?? s.status}</Badge>
                {timing}
              </span>
            }
          />
          <Stat
            label="Live galleries"
            value={`${s.active_events}${limit ? ` / ${limit}` : ""}`}
            hint={limit ? "Published galleries that haven't expired" : "No limit on this plan"}
          />
          <Stat label="AI credits" value={s.ai_credits} hint="One credit turns on Spotlight for one event" />
        </StatGroup>
      </section>

      {s.status === "past_due" ? (
        <Alert className="border-warning/20 bg-warning-subtle px-4 py-3">
          <AlertTitle className="text-ink">Your last payment didn&apos;t go through</AlertTitle>
          <AlertDescription className="text-ink-soft">
            Razorpay will try again. Check the card or UPI AutoPay you used
            {s.grace_ends_at ? ` before ${formatDate(s.grace_ends_at)}` : ""}, or choose a plan again below,
            to keep uploading and publishing.
          </AlertDescription>
        </Alert>
      ) : null}
      {s.status === "expired" ? (
        <Alert className="border-danger/20 bg-danger-subtle px-4 py-3">
          <AlertTitle className="text-ink">Your plan has ended</AlertTitle>
          <AlertDescription className="text-ink-soft">
            Shared galleries stay as they are. Choose a plan to upload and publish again.
          </AlertDescription>
        </Alert>
      ) : null}
      {nextPlan && s.status !== "expired" ? (
        <Alert className="border-info/20 bg-info-subtle px-4 py-3">
          <AlertTitle className="text-ink">
            {nextPlan.name} starts{" "}
            {s.status === "trialing" && s.trial_ends_at
              ? `when your trial ends on ${formatDate(s.trial_ends_at)}`
              : s.current_period_end
                ? `on ${formatDate(s.current_period_end)}`
                : "next"}
          </AlertTitle>
          <AlertDescription className="text-ink-soft">
            {nextPlan.price_paise
              ? `Razorpay charges ${formatPaise(nextPlan.price_paise + (nextPlan.gst_paise ?? 0))} including GST then, and every ${nextPlan.interval} after.`
              : "Nothing more will be charged."}
          </AlertDescription>
        </Alert>
      ) : null}
      {!s.payments_configured ? (
        <Alert className="border-info/20 bg-info-subtle px-4 py-3">
          <AlertTitle className="text-ink">Online payments aren&apos;t set up yet</AlertTitle>
          <AlertDescription className="text-ink-soft">
            Plans and packs can be bought here once the platform&apos;s Razorpay account is connected.
          </AlertDescription>
        </Alert>
      ) : null}

      <Section
        look="ruled"
        tone="brand"
        icon={Gauge}
        id="allowance"
        title="Your plan's allowance"
        description="Yearly counts look back 12 months; monthly counts start again on the 1st. Unlimited items aren't listed."
      >
        <Panel className="grid gap-5 sm:grid-cols-2">
          <div id="ai-credits" className="scroll-mt-24 sm:col-span-2">
            <AiCreditsMeter
              buying={buy.isPending}
              onBuy={
                !manage || !s.payments_configured
                  ? undefined
                  : (code) =>
                      buy.mutate(code, {
                        onSuccess: () => {
                          toast.success("Payment received");
                          void qc.invalidateQueries({ queryKey: aiCreditsKey });
                        },
                        onError: (e) => {
                          if (isDismissed(e)) return;
                          toast.error(e instanceof Error ? e.message : "The payment didn't go through.");
                        },
                      })
              }
            />
          </div>
          {LIMITS.filter((key) => key !== "ai_fill_per_month").map((key) => (
            <LimitMeter key={key} limit={key} always />
          ))}
        </Panel>
      </Section>

      <Section
        look="band"
        tone="gold"
        icon={Gem}
        id="plans"
        title="Plans"
        description="Prices are per billing period, with GST shown under each. Plans renew automatically by card or UPI AutoPay."
        actions={
          manage && s.can_cancel ? (
            <Button variant="ghost" size="sm" onClick={() => setConfirmCancel(true)}>
              Cancel renewal
            </Button>
          ) : null
        }
      >
        <PlanCards sub={s} onChoose={setChoosing} busy={!manage} />
      </Section>

      <Section
        look="ruled"
        tone="gold"
        icon={Sparkles}
        id="packs"
        title="Add-on packs"
        description="Spotlight packs turn on Spotlight for one wedding per event. Wedding packs add weddings beyond your plan's; they're used after your plan's and never expire."
      >
        {s.packs.length === 0 ? (
          <EmptyState
            tone="gold"
            title="No packs available"
            body="Add-on packs will appear here once they're published."
          />
        ) : (
          <Panel flush>
            <ul className="divide-line divide-y">
              {s.packs.map((p) => (
                <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                  <div className="min-w-0">
                    <p className="text-ink flex flex-wrap items-center gap-2 text-sm font-medium">
                      {p.name}
                      {p.price_placeholder ? <Badge variant="warning">Placeholder price</Badge> : null}
                    </p>
                    <p className="text-ink-soft text-sm">
                      {p.events} {p.kind === "weddings" ? "weddings" : "Spotlight events"}. {packPrice(p)}
                    </p>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!manage || !p.on_sale || !s.payments_configured || buy.isPending}
                    onClick={() =>
                      buy.mutate(p.code, {
                        onSuccess: () => toast.success("Payment received"),
                        onError: (e) => {
                          if (isDismissed(e)) return;
                          toast.error(e instanceof Error ? e.message : "The payment didn't go through.");
                        },
                      })
                    }
                  >
                    Buy {p.name}
                  </Button>
                </li>
              ))}
            </ul>
          </Panel>
        )}
      </Section>

      {can("finance.read") ? (
        <Section look="ruled" tone="gold" icon={Receipt} id="invoices" title="Payments and invoices">
          {payments.isPending ? <RowsSkeleton rows={2} /> : null}
          {payments.isError ? <ErrorState error={payments.error} onRetry={() => payments.refetch()} /> : null}
          {payments.data?.length === 0 ? (
            <EmptyState
              tone="gold"
              title="No payments yet"
              body="GST invoices for plans and packs you buy appear here."
            />
          ) : null}
          {payments.data?.length ? (
            <Panel flush>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="pl-5">Date</TableHead>
                    <TableHead>For</TableHead>
                    <TableHead className="text-right">Amount</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="pr-5">
                      <span className="sr-only">Invoice</span>
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {payments.data.map((p) => (
                    <TableRow key={p.id}>
                      <TableCell className="pl-5">{formatDate(p.created_at)}</TableCell>
                      <TableCell>{KIND[p.kind] ?? p.kind}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatPaise(p.amount_paise)}</TableCell>
                      <TableCell className="capitalize">{p.status}</TableCell>
                      <TableCell className="pr-5 text-right">
                        {p.invoice_number ? (
                          <a
                            className="text-ink hover:text-burgundy text-sm underline underline-offset-4"
                            href={`/api/v1/subscription/payments/${p.id}/invoice`}
                          >
                            Invoice {p.invoice_number}
                          </a>
                        ) : null}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Panel>
          ) : null}
        </Section>
      ) : null}

      <ChoosePlanDialog plan={choosing} sub={s} prefill={prefill} onClose={() => setChoosing(null)} />

      <AlertDialog open={confirmCancel} onOpenChange={setConfirmCancel}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Cancel renewal?</AlertDialogTitle>
            <AlertDialogDescription>
              {s.status === "trialing"
                ? "AutoPay is removed and nothing is charged. Your trial runs to its end."
                : `Nothing more is charged. ${s.plan.name} stays on until ${formatDate(s.current_period_end)}.`}{" "}
              {s.plans.some((p) => p.price_paise === 0)
                ? "After that you move to the Free plan."
                : "After that you'll need to choose a plan to keep uploading."}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep my plan</AlertDialogCancel>
            <AlertDialogAction
              className="bg-danger hover:bg-danger/90 text-white"
              disabled={cancel.isPending}
              onClick={() =>
                cancel.mutate(undefined, {
                  onSuccess: () => {
                    setConfirmCancel(false);
                    toast.success("Renewal cancelled");
                  },
                  onError: (e) => showError(e, "Couldn't cancel the renewal."),
                })
              }
            >
              Cancel renewal
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
