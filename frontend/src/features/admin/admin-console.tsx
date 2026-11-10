"use client";

import {
  Activity,
  Banknote,
  Building2,
  Calculator,
  CalendarClock,
  Gem,
  History,
  Sparkles,
} from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { PageContainer, PageHeader, Panel, Section } from "@/components/layout/page";
import { SubNav } from "@/components/layout/sub-nav";
import { Field } from "@/components/shared/form-layout";
import { RowActions } from "@/components/shared/row-actions";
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
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatDateTime, formatPaise, paiseToRupeesInput, rupeesToPaise } from "@/lib/format";

const fail = (fallback: string) => (e: unknown) =>
  toast.error(e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : fallback);

function Overview() {
  const q = useQuery({
    queryKey: ["admin", "overview"],
    queryFn: () => call(api.GET("/api/v1/admin/overview")),
  });
  if (q.isPending) return <RowsSkeleton rows={2} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const o = q.data;
  return (
    <div className="space-y-8">
      <Section icon={Building2} id="ad-business" title="Studios and revenue">
        <StatGroup>
          <Stat label="Studios" value={o.studios} />
          <Stat label="Paying" value={o.paying} tone="success" />
          <Stat label="On trial" value={o.trialing} />
          <Stat label="Suspended" value={o.suspended} tone={o.suspended ? "danger" : "default"} />
          <Stat label="Revenue, 30 days" value={formatPaise(o.revenue_30d_paise)} />
        </StatGroup>
      </Section>
      <Section icon={Activity} id="ad-activity" title="Activity">
        <StatGroup>
          <Stat label="Photos" value={o.photos.toLocaleString("en-IN")} />
          <Stat label="Faces indexed" value={o.faces.toLocaleString("en-IN")} />
          <Stat label="Guests" value={o.guests.toLocaleString("en-IN")} />
          <Stat label="Messages, 30 days" value={o.messages_30d.toLocaleString("en-IN")} />
        </StatGroup>
      </Section>
    </div>
  );
}

function StudioEditor({
  studio,
  plans,
  onClose,
}: {
  studio: S["StudioRow"];
  plans: S["PlanIn"][];
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const [plan, setPlan] = useState("");
  const [days, setDays] = useState("");
  const [credits, setCredits] = useState("");
  const save = useMutation({
    mutationFn: (body: S["StudioPatch"]) =>
      call(
        api.PATCH("/api/v1/admin/studios/{studio_id}", { params: { path: { studio_id: studio.id } }, body }),
      ),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["admin"] });
      toast.success("Studio updated");
      onClose();
    },
    onError: fail("Couldn't update the studio."),
  });
  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate({
          plan_code: plan || null,
          extend_days: days ? Number(days) : null,
          add_ai_credits: credits ? Number(credits) : null,
        });
      }}
    >
      <Field label="Change plan" htmlFor="ad-plan">
        <NativeSelect id="ad-plan" value={plan} onChange={(e) => setPlan(e.target.value)}>
          <option value="">Keep {studio.plan}</option>
          {plans.map((p) => (
            <option key={p.code} value={p.code}>
              {p.name}
            </option>
          ))}
        </NativeSelect>
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Extend by days" htmlFor="ad-days">
          <Input
            id="ad-days"
            type="number"
            min={1}
            max={365}
            value={days}
            onChange={(e) => setDays(e.target.value)}
          />
        </Field>
        <Field label="Add AI credits" htmlFor="ad-credits">
          <Input
            id="ad-credits"
            type="number"
            min={1}
            max={1000}
            value={credits}
            onChange={(e) => setCredits(e.target.value)}
          />
        </Field>
      </div>
      <DialogFooter className="justify-between sm:justify-between">
        <Button
          type="button"
          variant={studio.suspended ? "outline" : "destructive"}
          disabled={save.isPending}
          onClick={() => save.mutate({ suspended: !studio.suspended })}
        >
          {studio.suspended ? "Lift suspension" : "Suspend studio"}
        </Button>
        <Button type="submit" disabled={save.isPending || (!plan && !days && !credits)}>
          Save changes
        </Button>
      </DialogFooter>
    </form>
  );
}

function Studios() {
  const [q, setQ] = useState("");
  const [editing, setEditing] = useState<S["StudioRow"] | null>(null);
  const list = useQuery({
    queryKey: ["admin", "studios", q],
    queryFn: () => call(api.GET("/api/v1/admin/studios", { params: { query: { q: q || undefined } } })),
  });
  const plans = useQuery({
    queryKey: ["admin", "plans"],
    queryFn: () => call(api.GET("/api/v1/admin/plans")),
  });
  return (
    <Section
      icon={Building2}
      id="ad-studios"
      title="Studios"
      description="Every studio on the platform, newest first."
    >
      <Input
        type="search"
        aria-label="Search studios"
        placeholder="Search by studio name"
        className="max-w-sm"
        value={q}
        onChange={(e) => setQ(e.target.value)}
      />
      {list.isPending ? <RowsSkeleton /> : null}
      {list.isError ? <ErrorState error={list.error} onRetry={() => list.refetch()} /> : null}
      {list.data?.length === 0 ? (
        <EmptyState title="No studios found" body="Try another name, or clear the search." />
      ) : null}
      {list.data?.length ? (
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Studio</TableHead>
                <TableHead>Plan</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">AI credits</TableHead>
                <TableHead className="text-right">Photos</TableHead>
                <TableHead>Joined</TableHead>
                <TableHead>
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {list.data.map((s) => (
                <TableRow key={s.id}>
                  <TableCell>
                    <p className="text-ink font-medium">{s.name}</p>
                    <p className="text-ink-muted text-caption">{s.owner_email}</p>
                  </TableCell>
                  <TableCell>{s.plan}</TableCell>
                  <TableCell>
                    {s.suspended ? (
                      <Badge variant="danger">Suspended</Badge>
                    ) : (
                      <span className="capitalize">{s.status}</span>
                    )}
                    {s.status === "trialing" && s.trial_ends_at ? (
                      <p className="text-ink-muted text-caption">to {formatDate(s.trial_ends_at)}</p>
                    ) : null}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{s.ai_credits}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    {s.photos.toLocaleString("en-IN")}
                  </TableCell>
                  <TableCell>{formatDate(s.created_at)}</TableCell>
                  <TableCell className="w-12 text-right">
                    <RowActions
                      label={`Actions for ${s.name}`}
                      actions={[
                        { label: "Manage plan, credits or suspension", onSelect: () => setEditing(s) },
                      ]}
                    />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Panel>
      ) : null}
      <Dialog open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editing?.name}</DialogTitle>
            <DialogDescription>Changes are written to the audit log.</DialogDescription>
          </DialogHeader>
          {editing ? (
            <StudioEditor studio={editing} plans={plans.data ?? []} onClose={() => setEditing(null)} />
          ) : null}
        </DialogContent>
      </Dialog>
    </Section>
  );
}

function PlanRow({ plan }: { plan: S["PlanIn"] }) {
  const qc = useQueryClient();
  const [price, setPrice] = useState(paiseToRupeesInput(plan.price_paise));
  const [events, setEvents] = useState(plan.max_active_events ? String(plan.max_active_events) : "");
  const [ai, setAi] = useState(String(plan.ai_events_included ?? 0));
  const [visible, setVisible] = useState(plan.is_public ?? true);
  const [rzp, setRzp] = useState(plan.razorpay_plan_id ?? "");
  const save = useMutation({
    mutationFn: (body: S["PlanIn"]) => call(api.PUT("/api/v1/admin/plans", { body })),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["admin", "plans"] });
      toast.success(`${plan.name} saved`);
    },
    onError: fail("Couldn't save the plan."),
  });
  const invalidPrice = price !== "" && rupeesToPaise(price) === null;
  return (
    <TableRow>
      <TableCell>
        <p className="text-ink font-medium">{plan.name}</p>
        <p className="text-ink-muted text-caption">
          {plan.code}, per {plan.interval}
        </p>
      </TableCell>
      <TableCell>
        <Input
          aria-label={`${plan.name} price in rupees`}
          className="w-28"
          inputMode="decimal"
          placeholder="Not set"
          value={price}
          onChange={(e) => setPrice(e.target.value)}
        />
      </TableCell>
      <TableCell>
        <Input
          aria-label={`${plan.name} live events`}
          className="w-20"
          type="number"
          min={1}
          placeholder="No limit"
          value={events}
          onChange={(e) => setEvents(e.target.value)}
        />
      </TableCell>
      <TableCell>
        <Input
          aria-label={`${plan.name} AI events included`}
          className="w-20"
          type="number"
          min={0}
          value={ai}
          onChange={(e) => setAi(e.target.value)}
        />
      </TableCell>
      <TableCell>
        <Input
          aria-label={`${plan.name} Razorpay plan id`}
          className="w-36"
          value={rzp}
          onChange={(e) => setRzp(e.target.value)}
        />
      </TableCell>
      <TableCell>
        <input
          type="checkbox"
          aria-label={`${plan.name} on sale`}
          className="accent-ink size-4"
          checked={visible}
          onChange={(e) => setVisible(e.target.checked)}
        />
      </TableCell>
      <TableCell className="text-right">
        <Button
          size="sm"
          disabled={save.isPending || invalidPrice}
          onClick={() =>
            save.mutate({
              ...plan,
              price_paise: rupeesToPaise(price),
              max_active_events: events ? Number(events) : null,
              ai_events_included: Number(ai || 0),
              is_public: visible,
              razorpay_plan_id: rzp.trim() || null,
            })
          }
        >
          Save
        </Button>
      </TableCell>
    </TableRow>
  );
}

function PackRow({ pack }: { pack: S["PackIn"] }) {
  const qc = useQueryClient();
  const [price, setPrice] = useState(paiseToRupeesInput(pack.price_paise));
  const [visible, setVisible] = useState(pack.is_public ?? true);
  const save = useMutation({
    mutationFn: (body: S["PackIn"]) => call(api.PUT("/api/v1/admin/packs", { body })),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["admin", "packs"] });
      toast.success(`${pack.name} saved`);
    },
    onError: fail("Couldn't save the pack."),
  });
  return (
    <TableRow>
      <TableCell>
        <p className="text-ink font-medium">{pack.name}</p>
        <p className="text-ink-muted text-caption">
          {pack.code}, {pack.events} events
        </p>
      </TableCell>
      <TableCell>
        <Input
          aria-label={`${pack.name} price in rupees`}
          className="w-28"
          inputMode="decimal"
          placeholder="Not set"
          value={price}
          onChange={(e) => setPrice(e.target.value)}
        />
      </TableCell>
      <TableCell>
        <input
          type="checkbox"
          aria-label={`${pack.name} on sale`}
          className="accent-ink size-4"
          checked={visible}
          onChange={(e) => setVisible(e.target.checked)}
        />
      </TableCell>
      <TableCell className="text-right">
        <Button
          size="sm"
          disabled={save.isPending || (price !== "" && rupeesToPaise(price) === null)}
          onClick={() => save.mutate({ ...pack, price_paise: rupeesToPaise(price), is_public: visible })}
        >
          Save
        </Button>
      </TableCell>
    </TableRow>
  );
}

function Pricing() {
  const plans = useQuery({
    queryKey: ["admin", "plans"],
    queryFn: () => call(api.GET("/api/v1/admin/plans")),
  });
  const packs = useQuery({
    queryKey: ["admin", "packs"],
    queryFn: () => call(api.GET("/api/v1/admin/packs")),
  });
  return (
    <div className="space-y-8">
      <Section
        icon={Gem}
        id="ad-plans"
        title="Plans"
        description="Prices are in rupees, before GST. A plan or pack without a price can't be bought. Subscriptions also need the matching Razorpay plan id."
      >
        {plans.isPending ? <RowsSkeleton rows={3} /> : null}
        {plans.isError ? <ErrorState error={plans.error} onRetry={() => plans.refetch()} /> : null}
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Plan</TableHead>
                <TableHead>Price</TableHead>
                <TableHead>Live events</TableHead>
                <TableHead>AI events</TableHead>
                <TableHead>Razorpay plan</TableHead>
                <TableHead>On sale</TableHead>
                <TableHead>
                  <span className="sr-only">Save</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(plans.data ?? []).map((p) => (
                <PlanRow key={p.code} plan={p} />
              ))}
            </TableBody>
          </Table>
        </Panel>
      </Section>
      <Section icon={Sparkles} id="ad-packs" title="AI event packs">
        {packs.isPending ? <RowsSkeleton rows={2} /> : null}
        {packs.isError ? <ErrorState error={packs.error} onRetry={() => packs.refetch()} /> : null}
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Pack</TableHead>
                <TableHead>Price</TableHead>
                <TableHead>On sale</TableHead>
                <TableHead>
                  <span className="sr-only">Save</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(packs.data ?? []).map((p) => (
                <PackRow key={p.code} pack={p} />
              ))}
            </TableBody>
          </Table>
        </Panel>
      </Section>
    </div>
  );
}

function Payments() {
  const qc = useQueryClient();
  const list = useQuery({
    queryKey: ["admin", "payments"],
    queryFn: () => call(api.GET("/api/v1/admin/payments")),
  });
  const [refunding, setRefunding] = useState<S["PaymentRow"] | null>(null);
  const [amount, setAmount] = useState("");
  const refund = useMutation({
    mutationFn: ({ id, paise }: { id: string; paise: number }) =>
      call(
        api.POST("/api/v1/admin/payments/{payment_id}/refund", {
          params: { path: { payment_id: id } },
          body: { amount_paise: paise },
        }),
      ),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["admin", "payments"] });
      toast.success("Refund started");
      setRefunding(null);
    },
    onError: fail("Couldn't start the refund."),
  });
  const paise = rupeesToPaise(amount);
  const max = refunding ? refunding.amount_paise - refunding.refunded_paise : 0;
  return (
    <Section
      icon={Banknote}
      id="ad-payments"
      title="Payments"
      description="Plan and pack payments from every studio."
    >
      {list.isPending ? <RowsSkeleton /> : null}
      {list.isError ? <ErrorState error={list.error} onRetry={() => list.refetch()} /> : null}
      {list.data?.length === 0 ? (
        <EmptyState title="No payments yet" body="Payments appear here once studios buy a plan or pack." />
      ) : null}
      {list.data?.length ? (
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>When</TableHead>
                <TableHead>Studio</TableHead>
                <TableHead>For</TableHead>
                <TableHead className="text-right">Amount</TableHead>
                <TableHead className="text-right">Refunded</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Invoice</TableHead>
                <TableHead>
                  <span className="sr-only">Refund</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {list.data.map((p) => (
                <TableRow key={p.id}>
                  <TableCell>{formatDateTime(p.created_at)}</TableCell>
                  <TableCell>{p.studio_name}</TableCell>
                  <TableCell className="capitalize">{p.kind.replace("_", " ")}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatPaise(p.amount_paise)}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    {p.refunded_paise ? formatPaise(p.refunded_paise) : "—"}
                  </TableCell>
                  <TableCell className="capitalize">{p.status}</TableCell>
                  <TableCell>{p.invoice_number ?? "—"}</TableCell>
                  <TableCell className="w-12 text-right">
                    <RowActions
                      label={`Actions for the ${p.studio_name} payment`}
                      actions={[
                        {
                          label: "Refund",
                          destructive: true,
                          hidden: !(
                            (p.status === "captured" || p.status === "refunded") &&
                            p.refunded_paise < p.amount_paise
                          ),
                          onSelect: () => {
                            setRefunding(p);
                            setAmount(paiseToRupeesInput(p.amount_paise - p.refunded_paise));
                          },
                        },
                      ]}
                    />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Panel>
      ) : null}
      <Dialog open={refunding !== null} onOpenChange={(open) => !open && setRefunding(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Refund {refunding?.studio_name}</DialogTitle>
            <DialogDescription>
              Up to {formatPaise(max)} can be refunded. Razorpay sends the money back to the original payment
              method.
            </DialogDescription>
          </DialogHeader>
          <Field label="Amount in rupees" required htmlFor="refund-amount">
            <Input
              id="refund-amount"
              inputMode="decimal"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
          </Field>
          <DialogFooter>
            <Button
              variant="destructive"
              disabled={!refunding || !paise || paise > max || refund.isPending}
              onClick={() => refunding && paise && refund.mutate({ id: refunding.id, paise })}
            >
              Refund {paise ? formatPaise(paise) : ""}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Section>
  );
}

function Usage() {
  const q = useQuery({
    queryKey: ["admin", "usage"],
    queryFn: () => call(api.GET("/api/v1/admin/usage", { params: { query: { days: 30 } } })),
  });
  if (q.isPending) return <RowsSkeleton rows={3} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const u = q.data;
  const peak = Math.max(1, ...u.days.map((d) => d.photos));
  return (
    <div className="space-y-8">
      <StatGroup>
        <Stat label="Photos stored (web copies)" value={u.photos_total.toLocaleString("en-IN")} />
        <Stat label="Storage, estimated" value={`${u.storage_gb_estimate.toFixed(1)} GB`} />
        <Stat label="Monthly cost, estimated" value={formatPaise(u.monthly_cost_estimate_paise)} />
      </StatGroup>
      <Section icon={Calculator} id="ad-cost" title="Cost estimate by item">
        <Panel flush className="max-w-md">
          <ul className="divide-line divide-y text-sm">
            {Object.entries(u.cost_breakdown_paise).map(([k, v]) => (
              <li key={k} className="flex justify-between gap-4 px-5 py-2.5">
                <span className="text-ink-soft capitalize">{k.replace(/_/g, " ")}</span>
                <span className="text-ink tabular-nums">{formatPaise(v)}</span>
              </li>
            ))}
          </ul>
        </Panel>
      </Section>
      <Section icon={CalendarClock} id="ad-days" title="Last 30 days">
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Day</TableHead>
                <TableHead>Photos uploaded</TableHead>
                <TableHead className="text-right">Faces</TableHead>
                <TableHead className="text-right">Messages</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {u.days.map((d) => (
                <TableRow key={d.day}>
                  <TableCell>{formatDate(d.day)}</TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <span
                        className="bg-champagne h-2 rounded-sm"
                        style={{ width: `${(d.photos / peak) * 8}rem` }}
                        aria-hidden
                      />
                      <span className="tabular-nums">{d.photos}</span>
                    </div>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{d.faces}</TableCell>
                  <TableCell className="text-right tabular-nums">{d.messages}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Panel>
      </Section>
    </div>
  );
}

function Audit() {
  const [action, setAction] = useState("");
  const q = useQuery({
    queryKey: ["admin", "audit", action],
    queryFn: () =>
      call(api.GET("/api/v1/admin/audit", { params: { query: { action: action || undefined } } })),
  });
  return (
    <Section
      icon={History}
      id="ad-audit"
      title="Audit log"
      description="Studio and admin actions, newest first."
    >
      <Input
        type="search"
        aria-label="Filter by action"
        placeholder="Filter by action, e.g. admin.studio_updated"
        className="max-w-sm"
        value={action}
        onChange={(e) => setAction(e.target.value)}
      />
      {q.isPending ? <RowsSkeleton /> : null}
      {q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : null}
      {q.data?.length === 0 ? (
        <EmptyState
          title="No entries"
          body="Nothing matches that action. Clear the filter to see everything."
        />
      ) : null}
      {q.data?.length ? (
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>When</TableHead>
                <TableHead>Action</TableHead>
                <TableHead>Entity</TableHead>
                <TableHead>Details</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {q.data.map((r, i) => (
                <TableRow key={i}>
                  <TableCell className="whitespace-nowrap">{formatDateTime(r.when)}</TableCell>
                  <TableCell>{r.action}</TableCell>
                  <TableCell>{r.entity_type ?? "—"}</TableCell>
                  <TableCell
                    className="text-ink-soft text-caption max-w-md truncate"
                    title={JSON.stringify(r.data)}
                  >
                    {JSON.stringify(r.data)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Panel>
      ) : null}
    </Section>
  );
}

const TABS = [
  { key: "overview", label: "Overview" },
  { key: "studios", label: "Studios" },
  { key: "pricing", label: "Plans and packs" },
  { key: "payments", label: "Payments" },
  { key: "usage", label: "Usage and cost" },
  { key: "audit", label: "Audit log" },
] as const;
type TabKey = (typeof TABS)[number]["key"];

/** Platform admin. Each view has its own URL (`?tab=`) so it survives reloads and back/forward. */
export function AdminConsole() {
  const params = useSearchParams();
  const requested = params.get("tab");
  const tab: TabKey = TABS.some((t) => t.key === requested) ? (requested as TabKey) : "overview";
  return (
    <PageContainer>
      <div className="space-y-4">
        <PageHeader
          title="Platform admin"
          description="Studios, prices, payments and running costs across the whole platform."
        />
        <SubNav
          label="Admin sections"
          items={TABS.map((t) => ({ href: `/admin?tab=${t.key}`, label: t.label, match: "query" as const }))}
        />
      </div>
      {tab === "overview" ? <Overview /> : null}
      {tab === "studios" ? <Studios /> : null}
      {tab === "pricing" ? <Pricing /> : null}
      {tab === "payments" ? <Payments /> : null}
      {tab === "usage" ? <Usage /> : null}
      {tab === "audit" ? <Audit /> : null}
    </PageContainer>
  );
}
