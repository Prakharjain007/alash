"use client";

import { Banknote, BellRing, Building2, Calculator, Gem, History, Sparkles } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { PRODUCT_NAME } from "@/lib/brand";
import { PageContainer, PageHeader, Panel, Section } from "@/components/layout/page";
import { SubNav } from "@/components/layout/sub-nav";
import { Field } from "@/components/shared/form-layout";
import { RowActions } from "@/components/shared/row-actions";
import { Stat, StatGroup } from "@/components/shared/stat";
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
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { NativeSelect } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatDateTime, formatPaise, paiseToRupeesInput, rupeesToPaise } from "@/lib/format";

import {
  COMING_SOON,
  FEATURE_LABELS,
  FEATURES,
  type Feature,
  LIMIT_LABELS,
  LIMITS,
} from "@/features/subscription/entitlements";
import { BusinessInsights, SupportInbox, useInsights } from "./insights";

const fail = (fallback: string) => (e: unknown) =>
  toast.error(e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : fallback);

const SHOW_LABELS = {
  trial: "On trial",
  trial_ending: "Trial ending this week",
  paying: "Paying",
  past_due: "Payment due",
  suspended: "Suspended",
  drive_issue: "Drive needs reconnecting",
} as const;
type StudioFilter = keyof typeof SHOW_LABELS;

function Overview() {
  const q = useQuery({
    queryKey: ["admin", "overview"],
    queryFn: () => call(api.GET("/api/v1/admin/overview")),
  });
  const usage = useQuery({
    queryKey: ["admin", "usage"],
    queryFn: () => call(api.GET("/api/v1/admin/usage")),
  });
  const insights = useInsights();
  if (q.isPending) return <RowsSkeleton rows={2} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const o = q.data;
  const u = usage.data;
  const a = o.attention;
  const open = insights.data?.open_questions ?? 0;
  const todo = [
    open
      ? {
          href: "/admin?tab=support",
          text: `${open} ${open === 1 ? "question" : "questions"} from studios waiting`,
          hint: "Sent from Help & FAQ. Answer them in Support.",
        }
      : null,
    a.trials_ending
      ? {
          href: "/admin?tab=studios&show=trial_ending",
          text: `${a.trials_ending} trials end this week`,
          hint: "Follow up so they pick a plan.",
        }
      : null,
    a.past_due
      ? {
          href: "/admin?tab=studios&show=past_due",
          text: `${a.past_due} renewals failed`,
          hint: "Their payment didn't go through.",
        }
      : null,
    a.drive_issue
      ? {
          href: "/admin?tab=studios&show=drive_issue",
          text: `${a.drive_issue} studios must reconnect Google Drive`,
          hint: "Originals can't reach their Drive until they do.",
        }
      : null,
    a.webhooks_failed_7d
      ? {
          href: "/admin?tab=payments",
          text: `${a.webhooks_failed_7d} payment updates failed this week`,
          hint: "Check the payments against Razorpay.",
        }
      : null,
  ].filter((x): x is { href: string; text: string; hint: string } => x !== null);
  return (
    <div className="space-y-section">
      {todo.length > 0 ? (
        <Section look="band" icon={BellRing} id="ad-attention" title="Needs attention">
          <Panel flush>
            <ul className="divide-line divide-y">
              {todo.map((t) => (
                <li key={t.href + t.text}>
                  <Link
                    href={t.href}
                    className="hover:bg-paper flex flex-wrap items-center justify-between gap-2 px-5 py-3"
                  >
                    <span>
                      <span className="text-ink block text-sm font-medium">{t.text}</span>
                      <span className="text-ink-soft text-caption">{t.hint}</span>
                    </span>
                    <span className="text-burgundy text-sm font-medium">Open</span>
                  </Link>
                </li>
              ))}
            </ul>
          </Panel>
        </Section>
      ) : null}
      <Section look="band" icon={Building2} id="ad-business" title="Studios and revenue">
        <StatGroup>
          <Stat
            label="Studios"
            value={o.studios}
            hint={o.suspended ? `${o.suspended} suspended` : undefined}
          />
          <Stat label="Paying" value={o.paying} featured />
          <Stat label="On trial" value={o.trialing} />
          <Stat label="New, 30 days" value={o.new_30d} />
          <Stat label="Active, 30 days" value={o.active_30d} hint="Did any work in the app" />
          <Stat label="Revenue, 30 days" value={formatPaise(o.revenue_30d_paise)} />
        </StatGroup>
      </Section>
      <BusinessInsights />
      {u ? (
        <Section
          look="ruled"
          icon={Calculator}
          id="ad-cost"
          title="Running costs"
          description="Estimates from usage. Tune the unit costs from real bills."
        >
          <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
            <StatGroup>
              <Stat label="Monthly cost, estimated" value={formatPaise(u.monthly_cost_estimate_paise)} />
              <Stat label="Storage, estimated" value={`${u.storage_gb_estimate.toFixed(1)} GB`} />
            </StatGroup>
            <Panel flush>
              <ul className="divide-line divide-y text-sm" aria-label="Cost by item">
                {Object.entries(u.cost_breakdown_paise).map(([k, v]) => (
                  <li key={k} className="flex justify-between gap-4 px-5 py-2.5">
                    <span className="text-ink-soft">{COST_LABELS[k] ?? k}</span>
                    <span className="text-ink tabular-nums">{formatPaise(v)}</span>
                  </li>
                ))}
              </ul>
            </Panel>
          </div>
        </Section>
      ) : null}
    </div>
  );
}

const COST_LABELS: Record<string, string> = {
  r2_storage: "Photo storage (R2)",
  whatsapp: "WhatsApp messages",
  face_cpu: "Face matching (CPU)",
};

function StudioEditor({
  studio,
  plans,
  onSaved,
}: {
  studio: S["StudioRow"];
  plans: S["PlanIn"][];
  onSaved: () => void;
}) {
  const qc = useQueryClient();
  const [plan, setPlan] = useState("");
  const [days, setDays] = useState("");
  const [credits, setCredits] = useState("");
  const [assistantCredits, setAssistantCredits] = useState("");
  const [weddings, setWeddings] = useState("");
  const save = useMutation({
    mutationFn: (body: S["StudioPatch"]) =>
      call(
        api.PATCH("/api/v1/admin/studios/{studio_id}", { params: { path: { studio_id: studio.id } }, body }),
      ),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["admin"] });
      toast.success("Studio updated");
      setPlan("");
      setDays("");
      setCredits("");
      setAssistantCredits("");
      setWeddings("");
      onSaved();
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
          add_assistant_credits: assistantCredits ? Number(assistantCredits) : null,
          add_weddings: weddings ? Number(weddings) : null,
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
        <Field label="Add Spotlight event credits" htmlFor="ad-credits">
          <Input
            id="ad-credits"
            type="number"
            min={1}
            max={1000}
            value={credits}
            onChange={(e) => setCredits(e.target.value)}
          />
        </Field>
        <Field
          label="Add AI credits"
          htmlFor="ad-assistant-credits"
          hint="For the assistant, AI search and Fill with AI. Spent after the monthly ones; never expire."
        >
          <Input
            id="ad-assistant-credits"
            type="number"
            min={1}
            max={10000}
            value={assistantCredits}
            onChange={(e) => setAssistantCredits(e.target.value)}
          />
        </Field>
        <Field
          label="Add weddings"
          htmlFor="ad-weddings"
          hint="Beyond the plan's weddings a year. Used after the plan's; never expire."
        >
          <Input
            id="ad-weddings"
            type="number"
            min={1}
            max={1000}
            value={weddings}
            onChange={(e) => setWeddings(e.target.value)}
          />
        </Field>
      </div>
      <fieldset className="space-y-1">
        <legend className="text-ink-soft text-caption mb-1">Add-ons</legend>
        {ADDONS.map((f) => {
          const addons = studio.addons ?? [];
          const on = addons.includes(f);
          return (
            <label key={f} className="text-ink-soft flex min-h-9 items-center gap-2 text-sm">
              <Checkbox
                checked={on}
                disabled={save.isPending}
                onCheckedChange={(v) =>
                  save.mutate({
                    addons: (v ? [...addons, f] : addons.filter((a) => a !== f)) as Feature[],
                  })
                }
              />
              {FEATURE_LABELS[f]}
            </label>
          );
        })}
      </fieldset>
      <div className="flex flex-wrap justify-between gap-2 pt-2">
        <Button
          type="button"
          variant={studio.suspended ? "outline" : "destructive"}
          state={save.status}
          disabled={save.isPending}
          onClick={() => save.mutate({ suspended: !studio.suspended })}
        >
          {studio.suspended ? "Lift suspension" : "Suspend studio"}
        </Button>
        <Button type="submit" state={save.status} disabled={save.isPending || (!plan && !days && !credits)}>
          Save changes
        </Button>
      </div>
    </form>
  );
}

function StatusBadge({ s }: { s: S["StudioRow"] }) {
  if (s.suspended) return <Badge variant="danger">Suspended</Badge>;
  if (s.status === "active") return <Badge variant="success">Paying</Badge>;
  if (s.status === "trialing") return <Badge variant="info">On trial</Badge>;
  if (s.status === "past_due") return <Badge variant="warning">Payment due</Badge>;
  return <Badge variant="neutral">Cancelled</Badge>;
}

function renewal(s: S["StudioRow"]): string | null {
  if (s.status === "trialing" && s.trial_ends_at) return `Trial ends ${formatDate(s.trial_ends_at)}`;
  if (s.current_period_end) return `Renews ${formatDate(s.current_period_end)}`;
  return null;
}

function whatsapp(phone: string): string {
  return `https://wa.me/${phone.replace(/\D/g, "")}`;
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-ink-soft text-caption">{label}</dt>
      <dd className="text-ink text-sm break-words">{children}</dd>
    </div>
  );
}

/** Everything about one studio for support and sales, with the account actions. */
function StudioPanel({
  studioId,
  plans,
  onClose,
}: {
  studioId: string;
  plans: S["PlanIn"][];
  onClose: () => void;
}) {
  const q = useQuery({
    queryKey: ["admin", "studio", studioId],
    queryFn: () =>
      call(api.GET("/api/v1/admin/studios/{studio_id}", { params: { path: { studio_id: studioId } } })),
  });
  const d = q.data;
  const s = d?.studio;
  return (
    <Sheet open onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="bg-surface text-ink w-full gap-0 overflow-y-auto p-0 sm:max-w-lg">
        <SheetHeader className="border-line border-b px-6 py-5">
          <SheetTitle>{s?.name ?? "Studio"}</SheetTitle>
          <SheetDescription>
            {s ? [s.city, `joined ${formatDate(s.created_at)}`].filter(Boolean).join(", ") : "Loading"}
          </SheetDescription>
          {s ? (
            <div className="flex flex-wrap gap-2 pt-1">
              <StatusBadge s={s} />
              <Badge variant="neutral">{s.plan}</Badge>
              {s.drive_issue ? <Badge variant="warning">Drive needs reconnecting</Badge> : null}
            </div>
          ) : null}
        </SheetHeader>
        {q.isPending ? (
          <div className="p-6">
            <RowsSkeleton rows={4} />
          </div>
        ) : null}
        {q.isError ? (
          <div className="p-6">
            <ErrorState error={q.error} onRetry={() => q.refetch()} />
          </div>
        ) : null}
        {d && s ? (
          <div className="divide-line divide-y">
            <section className="space-y-3 px-6 py-5" aria-labelledby="ad-contact">
              <h3 id="ad-contact" className="text-subsection font-semibold">
                Contact
              </h3>
              <dl className="grid gap-3 sm:grid-cols-2">
                <Fact label="Owner">{s.owner_name ?? "—"}</Fact>
                <Fact label="Owner email">
                  {s.owner_email ? (
                    <a className="text-burgundy hover:underline" href={`mailto:${s.owner_email}`}>
                      {s.owner_email}
                    </a>
                  ) : (
                    "—"
                  )}
                </Fact>
                <Fact label="Owner phone">
                  {d.owner_phone ? (
                    <span className="flex flex-wrap gap-3">
                      <a className="text-burgundy hover:underline" href={`tel:${d.owner_phone}`}>
                        {d.owner_phone}
                      </a>
                      <a
                        className="text-burgundy hover:underline"
                        href={whatsapp(d.owner_phone)}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        WhatsApp
                      </a>
                    </span>
                  ) : (
                    "—"
                  )}
                </Fact>
                <Fact label="Studio phone or email">
                  {[d.studio_phone, d.studio_email].filter(Boolean).join(", ") || "—"}
                </Fact>
              </dl>
            </section>
            <section className="space-y-3 px-6 py-5" aria-labelledby="ad-sub">
              <h3 id="ad-sub" className="text-subsection font-semibold">
                Subscription
              </h3>
              <dl className="grid grid-cols-2 gap-3">
                <Fact label="Plan">{s.plan}</Fact>
                <Fact label="Status">{renewal(s) ?? "—"}</Fact>
                <Fact label="Spotlight event credits">{s.ai_credits}</Fact>
                <Fact label="Extra AI credits">{s.ai_addon_credits}</Fact>
                <Fact label="Extra weddings">{s.extra_weddings}</Fact>
                <Fact label="Last activity">
                  {s.last_active_at ? formatDateTime(s.last_active_at) : "None yet"}
                </Fact>
              </dl>
            </section>
            <section className="space-y-3 px-6 py-5" aria-labelledby="ad-usage">
              <h3 id="ad-usage" className="text-subsection font-semibold">
                Usage
              </h3>
              <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <Fact label="Team members">{d.usage.team}</Fact>
                <Fact label="Bookings">{d.usage.bookings}</Fact>
                <Fact label="Upcoming functions">{d.usage.upcoming_functions}</Fact>
                <Fact label="Live galleries">{d.usage.live_galleries}</Fact>
                <Fact label="Guests">{d.usage.guests}</Fact>
                <Fact label="Photos">
                  {s.photos.toLocaleString("en-IN")} ({d.usage.storage_gb_estimate.toFixed(1)} GB)
                </Fact>
              </dl>
            </section>
            <section className="space-y-3 px-6 py-5" aria-labelledby="ad-drive">
              <h3 id="ad-drive" className="text-subsection font-semibold">
                Google Drive
              </h3>
              {d.drives.length === 0 ? (
                <p className="text-ink-soft text-sm">
                  Not connected. Originals stay in staging until they connect.
                </p>
              ) : (
                <ul className="space-y-2 text-sm">
                  {d.drives.map((g, i) => (
                    <li key={i} className="flex flex-wrap items-center justify-between gap-2">
                      <span className="min-w-0 break-all">
                        {g.email ?? "Unknown account"}
                        {g.is_default ? <span className="text-ink-muted"> (default)</span> : null}
                      </span>
                      {g.status === "active" ? (
                        <Badge variant="success">Connected</Badge>
                      ) : (
                        <Badge variant="warning">Needs reconnecting</Badge>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <section className="space-y-3 px-6 py-5" aria-labelledby="ad-manage">
              <h3 id="ad-manage" className="text-subsection font-semibold">
                Manage
              </h3>
              <p className="text-ink-soft text-caption">Changes are written to the activity log.</p>
              <StudioEditor studio={s} plans={plans} onSaved={() => void q.refetch()} />
            </section>
            <section className="space-y-3 px-6 py-5" aria-labelledby="ad-recent">
              <h3 id="ad-recent" className="text-subsection font-semibold">
                Recent activity
              </h3>
              {d.recent.length === 0 ? (
                <p className="text-ink-soft text-sm">Nothing yet.</p>
              ) : (
                <ul className="space-y-2 text-sm">
                  {d.recent.map((r, i) => (
                    <li key={i} className="flex flex-wrap justify-between gap-x-3">
                      <span className="text-ink">{r.action}</span>
                      <span className="text-ink-muted text-caption">
                        {formatDateTime(r.when)}
                        {r.actor_email ? `, ${r.actor_email}` : ""}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        ) : null}
      </SheetContent>
    </Sheet>
  );
}

function Studios() {
  const params = useSearchParams();
  const router = useRouter();
  const requested = params.get("show");
  const show = requested && requested in SHOW_LABELS ? (requested as StudioFilter) : undefined;
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const list = useQuery({
    queryKey: ["admin", "studios", q, show],
    queryFn: () => call(api.GET("/api/v1/admin/studios", { params: { query: { q: q || undefined, show } } })),
  });
  const plans = useQuery({
    queryKey: ["admin", "plans"],
    queryFn: () => call(api.GET("/api/v1/admin/plans")),
  });
  return (
    <Section
      look="band"
      icon={Building2}
      id="ad-studios"
      title="Studios"
      description="Every studio on the platform, newest first. Open one for contact details, usage and actions."
    >
      <div className="flex flex-wrap items-center gap-2">
        <Input
          type="search"
          aria-label="Search studios"
          placeholder="Studio, city or owner email"
          className="max-w-sm"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <NativeSelect
          aria-label="Show"
          className="w-auto"
          value={show ?? ""}
          onChange={(e) =>
            router.replace(
              e.target.value ? `/admin?tab=studios&show=${e.target.value}` : "/admin?tab=studios",
            )
          }
        >
          <option value="">All studios</option>
          {Object.entries(SHOW_LABELS).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </NativeSelect>
      </div>
      {list.isPending ? <RowsSkeleton /> : null}
      {list.isError ? <ErrorState error={list.error} onRetry={() => list.refetch()} /> : null}
      {list.data?.length === 0 ? (
        <EmptyState
          title="No studios found"
          body={show ? "No studio matches this filter right now." : "Try another search, or clear it."}
        />
      ) : null}
      {list.data?.length ? (
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Studio</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Plan</TableHead>
                <TableHead className="text-right">Photos</TableHead>
                <TableHead>Last activity</TableHead>
                <TableHead>
                  <span className="sr-only">Open</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {list.data.map((s) => (
                <TableRow key={s.id}>
                  <TableCell>
                    <p className="text-ink font-medium">{s.name}</p>
                    <p className="text-ink-muted text-caption">{s.owner_email ?? "No owner"}</p>
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap gap-1.5">
                      <StatusBadge s={s} />
                      {s.drive_issue ? <Badge variant="warning">Drive</Badge> : null}
                    </div>
                    {renewal(s) ? <p className="text-ink-muted text-caption mt-1">{renewal(s)}</p> : null}
                  </TableCell>
                  <TableCell>{s.plan}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    {s.photos.toLocaleString("en-IN")}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {s.last_active_at ? formatDate(s.last_active_at) : "—"}
                  </TableCell>
                  <TableCell className="text-right">
                    <Button variant="outline" size="sm" onClick={() => setOpen(s.id)}>
                      Open
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Panel>
      ) : null}
      {open ? <StudioPanel studioId={open} plans={plans.data ?? []} onClose={() => setOpen(null)} /> : null}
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
  const [editing, setEditing] = useState(false);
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
      <TableCell>
        <Button size="sm" variant="outline" onClick={() => setEditing(true)}>
          Edit {plan.name} features
        </Button>
        {editing ? <PlanEntitlements plan={plan} onClose={() => setEditing(false)} /> : null}
      </TableCell>
      <TableCell className="text-right">
        <Button
          size="sm"
          state={save.status}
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

/** One plan's switches and count limits. A blank limit means unlimited; prices stay in the row. */
function PlanEntitlements({ plan, onClose }: { plan: S["PlanIn"]; onClose: () => void }) {
  const qc = useQueryClient();
  const [features, setFeatures] = useState<Record<string, boolean>>({ ...(plan.features ?? {}) });
  const [limits, setLimits] = useState<Record<string, string>>(
    Object.fromEntries(LIMITS.map((k) => [k, plan.limits?.[k] == null ? "" : String(plan.limits[k])])),
  );
  const save = useMutation({
    mutationFn: (body: S["PlanIn"]) => call(api.PUT("/api/v1/admin/plans", { body })),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["admin", "plans"] });
      toast.success(`${plan.name} features saved`);
      onClose();
    },
    onError: fail("Couldn't save the plan's features."),
  });
  const bad = LIMITS.some((k) => limits[k] !== "" && !(Number(limits[k]) >= 0));
  return (
    <Sheet open onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="bg-surface text-ink w-full gap-0 overflow-y-auto p-0 sm:max-w-lg">
        <SheetHeader className="border-line border-b px-6 py-5">
          <SheetTitle>{plan.name} features and limits</SheetTitle>
          <SheetDescription>Studios on this plan get these from their next page load.</SheetDescription>
        </SheetHeader>
        <form
          className="space-y-6 px-6 py-5"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate({
              ...plan,
              features,
              limits: Object.fromEntries(LIMITS.map((k) => [k, limits[k] === "" ? null : Number(limits[k])])),
            });
          }}
        >
          <fieldset className="space-y-2">
            <legend className="text-ink mb-2 font-medium">Features</legend>
            {FEATURES.map((f) => (
              <label key={f} className="text-ink-soft flex min-h-9 items-center gap-2 text-sm">
                <Checkbox
                  checked={Boolean(features[f])}
                  onCheckedChange={(v) => setFeatures((cur) => ({ ...cur, [f]: Boolean(v) }))}
                />
                {FEATURE_LABELS[f]}
                {COMING_SOON.has(f) ? <Badge variant="neutral">Coming soon</Badge> : null}
              </label>
            ))}
          </fieldset>
          <fieldset className="grid gap-4 sm:grid-cols-2">
            <legend className="text-ink mb-2 font-medium">Limits (blank for unlimited)</legend>
            {LIMITS.map((k) => (
              <Field key={k} label={LIMIT_LABELS[k]} htmlFor={`lim-${plan.code}-${k}`}>
                <Input
                  id={`lim-${plan.code}-${k}`}
                  type="number"
                  min={0}
                  placeholder="Unlimited"
                  value={limits[k]}
                  onChange={(e) => setLimits((cur) => ({ ...cur, [k]: e.target.value }))}
                />
              </Field>
            ))}
          </fieldset>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" state={save.status} disabled={save.isPending || bad}>
              Save features
            </Button>
          </div>
        </form>
      </SheetContent>
    </Sheet>
  );
}

/** Add-ons a studio can buy on top of its plan. Only the builder is sold this way today. */
const ADDONS: Feature[] = ["document_builder"];

/** What one unit of a pack is, by kind. */
const PACK_UNITS: Record<S["PackIn"]["kind"] & string, string> = {
  spotlight: "Spotlight events",
  weddings: "weddings",
  assistant: "AI credits",
};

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
          {pack.code}, {pack.events} {PACK_UNITS[pack.kind ?? "spotlight"]}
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
          state={save.status}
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
        look="band"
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
                <TableHead>Features and limits</TableHead>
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
      <Section
        look="ruled"
        icon={Sparkles}
        id="ad-packs"
        title="Add-on packs"
        description="Spotlight events, more weddings and AI credits. A pack without a price isn't on sale."
      >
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
      look="band"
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

function Audit() {
  const [action, setAction] = useState("");
  const [signIns, setSignIns] = useState(false);
  const q = useQuery({
    queryKey: ["admin", "audit", action, signIns],
    queryFn: () =>
      call(
        api.GET("/api/v1/admin/audit", {
          params: { query: { action: action || undefined, sign_ins: signIns } },
        }),
      ),
  });
  return (
    <Section
      look="ruled"
      icon={History}
      id="ad-audit"
      title="Activity log"
      description="Studio and admin actions, newest first. Sign-ins are hidden unless you ask for them."
    >
      <div className="flex flex-wrap items-center gap-2">
        <Input
          type="search"
          aria-label="Filter by action"
          placeholder="Filter by action, e.g. admin.studio_updated"
          className="max-w-sm"
          value={action}
          onChange={(e) => setAction(e.target.value)}
        />
        <label className="text-ink-soft flex min-h-9 items-center gap-2 text-sm">
          <Checkbox checked={signIns} onCheckedChange={(v) => setSignIns(Boolean(v))} />
          Show sign-ins
        </label>
      </div>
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
                <TableHead>Studio</TableHead>
                <TableHead>By</TableHead>
                <TableHead>Details</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {q.data.map((r, i) => (
                <TableRow key={i}>
                  <TableCell className="whitespace-nowrap">{formatDateTime(r.when)}</TableCell>
                  <TableCell>{r.action}</TableCell>
                  <TableCell>{r.studio_name ?? "—"}</TableCell>
                  <TableCell className="text-ink-soft">{r.actor_email ?? "System"}</TableCell>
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
  { key: "support", label: "Support" },
  { key: "audit", label: "Activity log" },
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
          title={`${PRODUCT_NAME} admin`}
          description="Run the platform: studios and their plans, revenue, AI usage, prices, payments, support questions and running costs."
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
      {tab === "support" ? <SupportInbox /> : null}
      {tab === "audit" ? <Audit /> : null}
    </PageContainer>
  );
}
