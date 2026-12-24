"use client";

import { toast } from "sonner";

import { EmptyState, ErrorState } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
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
import { Skeleton } from "@/components/ui/skeleton";
import type { S } from "@/features/studio-data";
import { isDismissed, useChoosePlan, usePlanQuote } from "@/features/subscription/api";
import { COMING_SOON, type Feature, FEATURE_LABELS } from "@/features/subscription/entitlements";
import type { Prefill } from "@/features/subscription/razorpay";
import { ApiError } from "@/lib/api/errors";
import { formatDate, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

type Plan = S["PlanOut"];
type Sub = S["SubscriptionOut"];

const PER: Record<string, string> = { year: "a year", month: "a month" };

/** Big price figure with the GST line under it. Prices always come from the API. */
export function PlanPrice({ plan }: { plan: Plan }) {
  if (plan.price_paise === null) return <p className="text-ink-soft text-sm">Price not set yet</p>;
  const gst = plan.gst_paise ?? 0;
  return (
    <div>
      <p className="text-ink">
        <span className="font-display text-3xl leading-9 font-semibold tabular-nums">
          {plan.price_paise === 0 ? "Free" : formatPaise(plan.price_paise)}
        </span>
        {plan.price_paise ? <span className="text-ink-soft text-sm"> {PER[plan.interval] ?? ""}</span> : null}
      </p>
      <p className="text-ink-muted text-caption">
        {plan.price_paise === 0
          ? "Nothing to pay"
          : `${formatPaise(plan.price_paise + gst)} including ${formatPaise(gst)} GST`}
      </p>
    </div>
  );
}

function limits(p: Plan): string[] {
  return [
    p.max_active_events ? `${p.max_active_events} live galleries at a time` : "Unlimited live galleries",
    p.ai_events_included ? `${p.ai_events_included} Spotlight events included` : "Spotlight with event packs",
    `Galleries stay live for ${p.gallery_days >= 365 ? "a year" : `${p.gallery_days} days`}`,
  ];
}

/** Where a plan stands for this studio, or null when it can be chosen. */
function planState(p: Plan, sub: Sub): string | null {
  if (sub.renews_with?.code === p.code) {
    return sub.status === "trialing" ? "Starts when your trial ends" : "Starts at your next renewal";
  }
  if (sub.scheduled_plan?.code === p.code) return "Starts when this period ends";
  if (p.code === sub.plan.code && sub.status === "active" && !sub.cancel_at_period_end && !sub.renews_with) {
    return "Your plan";
  }
  return null;
}

/** The plan catalogue as cards: price, limits and a Choose button each. */
export function PlanCards({
  sub,
  onChoose,
  busy,
  className,
}: {
  sub: Sub;
  onChoose: (plan: Plan) => void;
  busy?: boolean;
  /** Grid columns: the signed-in pages have a sidebar, onboarding doesn't. */
  className?: string;
}) {
  if (sub.plans.length === 0) {
    return (
      <EmptyState
        tone="gold"
        title="No plans available"
        body="Plans will appear here once they're published."
      />
    );
  }
  return (
    <ul className={cn("grid gap-4 sm:grid-cols-2 xl:grid-cols-3", className)}>
      {sub.plans.map((p) => {
        const current = p.code === sub.plan.code && sub.status !== "expired";
        const state = planState(p, sub);
        const canPay = sub.payments_configured || p.price_paise === 0;
        return (
          <li
            key={p.id}
            className={cn(
              "bg-surface shadow-card flex flex-col gap-4 rounded-2xl border p-5",
              current ? "border-oxblood" : "border-line",
            )}
          >
            <div className="space-y-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-ink text-subsection font-semibold">{p.name}</h3>
                {current ? (
                  <Badge variant="neutral">{sub.status === "trialing" ? "On trial" : "Current"}</Badge>
                ) : null}
              </div>
              {p.description ? <p className="text-ink-soft text-sm">{p.description}</p> : null}
            </div>
            <div className="space-y-2">
              <PlanPrice plan={p} />
              {p.price_placeholder ? <Badge variant="warning">Placeholder price</Badge> : null}
            </div>
            <ul className="text-ink-soft border-line space-y-1.5 border-t pt-4 text-sm">
              {limits(p).map((line) => (
                <li key={line}>{line}</li>
              ))}
              {p.features
                .filter((f): f is Feature => f in FEATURE_LABELS && !COMING_SOON.has(f as Feature))
                .map((f) => (
                  <li key={f}>{FEATURE_LABELS[f]}</li>
                ))}
            </ul>
            {p.coming_soon?.length ? (
              // Not built yet: listed apart so a plan is never bought for them.
              <p className="text-ink-muted text-caption">
                <Badge variant="neutral" className="mr-1.5">
                  Coming soon
                </Badge>
                {p.coming_soon.map((f) => FEATURE_LABELS[f as Feature] ?? f).join(", ")}
              </p>
            ) : null}
            <div className="mt-auto pt-1">
              {state ? (
                <p className="text-ink text-sm font-medium">{state}</p>
              ) : (
                <Button
                  className="w-full"
                  variant="outline"
                  disabled={!p.on_sale || !canPay || busy}
                  onClick={() => onChoose(p)}
                >
                  {!p.on_sale
                    ? "Not on sale yet"
                    : p.price_paise === 0
                      ? "Switch to Free"
                      : `Choose ${p.name}`}
                </Button>
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

/** What confirming will do, in the studio's words, from the server's quote. */
function QuoteSummary({ quote, sub }: { quote: S["ChangeQuoteOut"]; sub: Sub }) {
  const plan = quote.plan;
  const per = PER[plan.interval] ?? "";
  const renews = `${formatPaise(quote.recurring_paise)} ${per} including GST`;
  const firstCharge = quote.first_charge_at ? formatDate(quote.first_charge_at) : "";
  // Free waits for the trial or a paid period to run out; otherwise it applies at once.
  const startsLater =
    sub.status === "trialing" ||
    (sub.status !== "expired" && Boolean(sub.current_period_end && sub.plan.price_paise));
  switch (quote.kind) {
    case "trial":
      return (
        <p>
          Nothing to pay today. Razorpay sets up AutoPay now with a small check that is refunded. Your trial
          continues, and {plan.name} starts on {firstCharge} at {renews}.
        </p>
      );
    case "new":
      return (
        <p>
          You pay {formatPaise(quote.charge_now_paise)} today, including{" "}
          {formatPaise(quote.charge_now_gst_paise)} GST. It renews automatically at {renews} until you cancel.
        </p>
      );
    case "upgrade":
      return (
        <p>
          {plan.name} starts now. You pay {formatPaise(quote.charge_now_paise)} today for the rest of this
          billing period, including {formatPaise(quote.charge_now_gst_paise)} GST. From {firstCharge} it
          renews at {renews}.
        </p>
      );
    case "change":
      return (
        <p>
          Nothing to pay today. {sub.plan.name} runs until {formatDate(quote.starts_at)}, then {plan.name}{" "}
          starts at {renews}.
        </p>
      );
    case "free":
      return startsLater ? (
        <p>
          Nothing to pay. Renewal stops, {sub.plan.name} runs until {formatDate(quote.starts_at)}, and then
          you move to {plan.name}.
        </p>
      ) : (
        <p>Nothing to pay. You move to {plan.name} now.</p>
      );
    default:
      return <p>You&apos;re already on this plan.</p>;
  }
}

function confirmLabel(quote: S["ChangeQuoteOut"]): string {
  if (quote.kind === "free") return `Switch to ${quote.plan.name}`;
  if (quote.charge_now_paise > 0) return `Pay ${formatPaise(quote.charge_now_paise)}`;
  return "Set up AutoPay";
}

/** Confirms a plan choice with the server's quote, then runs checkout. */
export function ChoosePlanDialog({
  plan,
  sub,
  prefill,
  onClose,
  onChosen,
}: {
  plan: Plan | null;
  sub: Sub;
  prefill: Prefill;
  onClose: () => void;
  onChosen?: () => void;
}) {
  const quote = usePlanQuote(plan?.code ?? null);
  const choose = useChoosePlan(prefill);
  const q = quote.data;

  function confirm() {
    if (!plan) return;
    choose.mutate(plan.code, {
      onSuccess: () => {
        toast.success(
          q?.kind === "free"
            ? `${plan.name} is set`
            : q?.charge_now_paise
              ? "Payment received"
              : "AutoPay set up",
        );
        onClose();
        onChosen?.();
      },
      onError: (e) => {
        if (isDismissed(e)) return;
        toast.error(
          e instanceof ApiError || e instanceof Error ? e.message : "The payment didn't go through.",
        );
      },
    });
  }

  return (
    <Dialog open={plan !== null} onOpenChange={(open) => !open && !choose.isPending && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Choose {plan?.name}</DialogTitle>
          <DialogDescription>
            Payments are made securely through Razorpay, by card or UPI AutoPay.
          </DialogDescription>
        </DialogHeader>
        {quote.isPending ? (
          <div className="space-y-2" aria-label="Working out the price">
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-4 w-3/4" />
          </div>
        ) : quote.isError ? (
          <ErrorState error={quote.error} onRetry={() => quote.refetch()} />
        ) : q ? (
          <div className="text-ink space-y-4 text-sm">
            <QuoteSummary quote={q} sub={sub} />
            {q.warnings.length ? (
              <Alert className="border-warning/20 bg-warning-subtle px-4 py-3">
                <AlertDescription className="text-ink space-y-1">
                  {q.warnings.map((w) => (
                    <p key={w}>{w}</p>
                  ))}
                </AlertDescription>
              </Alert>
            ) : null}
            {q.plan.price_placeholder ? (
              <p className="text-ink-muted text-caption">
                This price is a placeholder for testing. It can&apos;t be bought on the live site.
              </p>
            ) : null}
          </div>
        ) : null}
        <DialogFooter>
          <Button variant="ghost" onClick={onClose} state={choose.status} disabled={choose.isPending}>
            Not now
          </Button>
          <Button onClick={confirm} disabled={!q || q.kind === "current" || choose.isPending}>
            {choose.isPending ? "Working…" : q ? confirmLabel(q) : "Continue"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
