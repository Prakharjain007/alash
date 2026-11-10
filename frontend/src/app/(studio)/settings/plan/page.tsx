"use client";

import { Gem, Receipt, Sparkles } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useMe } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { payWithRazorpay } from "@/features/subscription/razorpay";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

const STATUS: Record<string, string> = {
  trialing: "Free trial",
  active: "Active",
  past_due: "Payment due",
  expired: "Expired",
  cancelled: "Cancelled",
};

const STATUS_TONE: Record<string, "success" | "info" | "warning" | "danger"> = {
  trialing: "info",
  active: "success",
  past_due: "warning",
  expired: "danger",
  cancelled: "danger",
};

function price(paise: number | null, gst: number | null, interval?: string) {
  if (paise === null) return "Price not set yet";
  const per = interval ? ` a ${interval}` : "";
  return `${formatPaise(paise)}${per} + ${formatPaise(gst ?? 0)} GST`;
}

/** Big price figure with the GST line under it. Prices always come from the API. */
function PlanPrice({ paise, gst, interval }: { paise: number | null; gst: number | null; interval: string }) {
  if (paise === null) return <p className="text-ink-soft text-sm">Price not set yet</p>;
  return (
    <div>
      <p className="text-ink">
        <span className="font-display text-3xl leading-9 font-semibold">{formatPaise(paise)}</span>
        <span className="text-ink-soft text-sm"> a {interval}</span>
      </p>
      <p className="text-ink-muted text-caption">
        {paise === 0
          ? "Nothing to pay"
          : `${formatPaise(paise + (gst ?? 0))} including ${formatPaise(gst ?? 0)} GST`}
      </p>
    </div>
  );
}

export default function PlanPage() {
  const me = useMe();
  const qc = useQueryClient();
  const sub = useQuery({ queryKey: ["subscription"], queryFn: () => call(api.GET("/api/v1/subscription")) });
  const payments = useQuery({
    queryKey: ["subscription", "payments"],
    queryFn: () => call(api.GET("/api/v1/subscription/payments")),
  });

  const pay = useMutation({
    mutationFn: async (what: { plan: string } | { pack: string }) => {
      const checkout = await call(
        "plan" in what
          ? api.POST("/api/v1/subscription/checkout", { body: { plan_code: what.plan } })
          : api.POST("/api/v1/subscription/ai-packs/checkout", { body: { pack_code: what.pack } }),
      );
      const signed = await payWithRazorpay(checkout, {
        name: me.user.full_name,
        email: me.user.email,
        contact: me.user.phone,
      });
      return call(api.POST("/api/v1/subscription/verify", { body: signed }));
    },
    onSuccess: (data) => {
      qc.setQueryData(["subscription"], data);
      void qc.invalidateQueries({ queryKey: ["subscription", "payments"] });
      toast.success("Payment received. Thank you.");
    },
    onError: (e) => {
      if (e instanceof Error && e.message === "dismissed") return;
      toast.error(e instanceof ApiError || e instanceof Error ? e.message : "The payment didn't go through.");
    },
  });

  if (sub.isPending) return <RowsSkeleton />;
  if (sub.isError) return <ErrorState error={sub.error} onRetry={() => sub.refetch()} />;
  const s = sub.data;
  const limit = s.plan.max_active_events;

  return (
    <>
      <PageHeader
        title="Plan and AI credits"
        description="Your plan sets how many live events you can run. AI credits turn on selfie search for one event each."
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
                {s.status === "trialing" && s.trial_ends_at
                  ? `Trial ends ${formatDate(s.trial_ends_at)}`
                  : null}
                {s.status !== "trialing" && s.current_period_end
                  ? `Renews ${formatDate(s.current_period_end)}`
                  : null}
              </span>
            }
          />
          <Stat
            label="Live events"
            value={`${s.active_events}${limit ? ` / ${limit}` : ""}`}
            hint={limit ? "Shared galleries that haven't expired" : "No limit on this plan"}
          />
          <Stat
            label="AI credits"
            value={s.ai_credits}
            hint="One credit turns on selfie search for one event"
          />
        </StatGroup>
      </section>

      {!s.payments_configured ? (
        <Alert className="border-info/20 bg-info-subtle px-4 py-3">
          <AlertTitle className="text-ink">Online payments aren&apos;t set up yet</AlertTitle>
          <AlertDescription className="text-ink-soft">
            Plans and packs can be bought here once the platform&apos;s Razorpay account is connected.
          </AlertDescription>
        </Alert>
      ) : null}

      <Section
        icon={Gem}
        id="plans"
        title="Plans"
        description="Prices are per billing period, with GST shown under each."
      >
        {s.plans.length === 0 ? (
          <EmptyState title="No plans available" body="Plans will appear here once they're published." />
        ) : (
          <ul className="grid gap-4 md:grid-cols-3">
            {s.plans.map((p) => {
              const current = p.code === s.plan.code;
              return (
                <li
                  key={p.id}
                  className={cn(
                    "bg-surface flex flex-col gap-4 rounded-lg border p-5",
                    current ? "border-oxblood" : "border-line",
                  )}
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-ink text-subsection font-semibold">{p.name}</h3>
                      {current ? <Badge variant="neutral">Current</Badge> : null}
                    </div>
                    {p.description ? <p className="text-ink-soft text-sm">{p.description}</p> : null}
                  </div>
                  <PlanPrice paise={p.price_paise} gst={p.gst_paise} interval={p.interval} />
                  <ul className="text-ink-soft border-line space-y-1.5 border-t pt-4 text-sm">
                    <li>
                      {p.max_active_events
                        ? `${p.max_active_events} live events at a time`
                        : "Unlimited live events"}
                    </li>
                    <li>
                      {p.ai_events_included
                        ? `${p.ai_events_included} AI events included`
                        : "AI events sold as packs"}
                    </li>
                  </ul>
                  <div className="mt-auto pt-1">
                    {current && s.status === "active" ? (
                      <p className="text-ink text-sm font-medium">Your plan</p>
                    ) : p.price_paise === 0 ? (
                      <p className="text-ink-soft text-sm">Included</p>
                    ) : (
                      <Button
                        className="w-full"
                        variant={current ? "default" : "outline"}
                        disabled={!p.on_sale || !s.payments_configured || pay.isPending}
                        onClick={() => pay.mutate({ plan: p.code })}
                      >
                        {p.on_sale ? (current ? "Renew" : `Choose ${p.name}`) : "Not on sale yet"}
                      </Button>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Section>

      <Section
        icon={Sparkles}
        id="packs"
        title="AI event packs"
        description="Each event in a pack turns on selfie search for one wedding."
      >
        {s.packs.length === 0 ? (
          <EmptyState
            title="No packs available"
            body="AI event packs will appear here once they're published."
          />
        ) : (
          <Panel flush>
            <ul className="divide-line divide-y">
              {s.packs.map((p) => (
                <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                  <div className="min-w-0">
                    <p className="text-ink text-sm font-medium">{p.name}</p>
                    <p className="text-ink-soft text-sm">
                      {p.events} events. {price(p.price_paise, p.gst_paise)}
                    </p>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!p.on_sale || !s.payments_configured || pay.isPending}
                    onClick={() => pay.mutate({ pack: p.code })}
                  >
                    Buy
                  </Button>
                </li>
              ))}
            </ul>
          </Panel>
        )}
      </Section>

      <Section icon={Receipt} id="invoices" title="Payments and invoices">
        {payments.isPending ? <RowsSkeleton rows={2} /> : null}
        {payments.isError ? <ErrorState error={payments.error} onRetry={() => payments.refetch()} /> : null}
        {payments.data?.length === 0 ? (
          <EmptyState title="No payments yet" body="Invoices for plans and packs you buy appear here." />
        ) : null}
        {payments.data?.length ? (
          <Panel flush>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Date</TableHead>
                  <TableHead>For</TableHead>
                  <TableHead className="text-right">Amount</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>
                    <span className="sr-only">Invoice</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {payments.data.map((p: S["PlatformPaymentOut"]) => (
                  <TableRow key={p.id}>
                    <TableCell>{formatDate(p.created_at)}</TableCell>
                    <TableCell className="capitalize">{p.kind.replace("_", " ")}</TableCell>
                    <TableCell className="text-right tabular-nums">{formatPaise(p.amount_paise)}</TableCell>
                    <TableCell className="capitalize">{p.status}</TableCell>
                    <TableCell className="text-right">
                      {p.invoice_number ? (
                        <a
                          className="text-ink text-sm underline underline-offset-4"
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
    </>
  );
}
