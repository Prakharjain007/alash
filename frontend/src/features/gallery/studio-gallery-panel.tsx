"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  ChartColumn,
  Copy,
  MessageCircle,
  RefreshCw,
  ScanFace,
  Settings2,
  Star,
  UserPlus,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { FlowStep } from "@/components/shared/flow-step";
import { RowActions } from "@/components/shared/row-actions";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useCan } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { PhoneInput } from "@/components/shared/phone-input";

import { galleryKeys, useGallery, useInsights, usePeople } from "./api";
import {
  GallerySettingsSheet,
  settingsSummary,
  useSaveGallery,
  type SettingsGroup,
} from "./gallery-settings";
import { MergedPicks, pickCounts, SelectionProgress, usePicks } from "./selection-panel";

function copy(text: string, what: string) {
  void navigator.clipboard.writeText(text).then(() => toast.success(`${what} copied`));
}

function wa(phone: string | null | undefined, text: string) {
  return `https://wa.me/${(phone ?? "").replace(/\D/g, "")}?text=${encodeURIComponent(text)}`;
}

const selectionMessage = (g: S["GalleryOut"], link: string) =>
  `Your photos from ${g.title} are ready to choose: ${link}${g.access_mode === "pin" ? " (we'll share the PIN separately)" : ""}`;

/**
 * The top of the gallery tab: where the gallery stands, how it is set up in one line, the settings
 * button, and the one thing to do next as the only primary button.
 */
function GalleryStatus({
  g,
  orderId,
  clientPhone,
  onSettings,
}: {
  g: S["GalleryOut"];
  orderId: string;
  clientPhone: string | null;
  onSettings: (group?: SettingsGroup) => void;
}) {
  const save = useSaveGallery(orderId);
  const summary = settingsSummary(g);
  const needsPin = !g.published && g.access_mode === "pin" && !g.pin_set;
  const submitted = g.selectors.filter((x) => x.submitted_at).length;
  const couple = g.selectors.find((s) => s.is_primary);
  const setup = [
    summary.access,
    g.watermark ? "watermarked" : "no watermark",
    g.client_downloads || g.guest_downloads ? "downloads on" : "downloads off",
    g.ai_enabled ? "selfie search on" : "selfie search off",
  ].join(", ");

  let next: React.ReactNode = null;
  if (needsPin) next = <Button onClick={() => onSettings("access")}>Set a PIN</Button>;
  else if (!g.published)
    next = <Button onClick={() => save({ published: true }, "Gallery shared")}>Share the gallery</Button>;
  else if (couple && !couple.submitted_at)
    next = (
      <a
        className={buttonVariants()}
        target="_blank"
        rel="noopener noreferrer"
        href={wa(couple.phone ?? clientPhone, selectionMessage(g, couple.link))}
      >
        <MessageCircle className="size-4" aria-hidden /> Send to the couple
      </a>
    );

  return (
    <Panel className="flex flex-wrap items-center justify-between gap-4">
      <div className="min-w-0 space-y-1">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <Badge variant={g.published ? "success" : "neutral"}>
            {g.published ? "Shared" : "Not shared yet"}
          </Badge>
          <span className="text-ink text-sm font-medium tabular-nums">{g.photo_count} photos</span>
          {g.selectors.length ? (
            <span className="text-ink-soft text-sm tabular-nums">
              {submitted} of {g.selectors.length} submitted
            </span>
          ) : null}
          {g.published ? (
            <span className="text-ink-soft text-sm">Links work until {formatDate(g.expires_at)}</span>
          ) : null}
        </div>
        <p className="text-ink-muted text-caption">
          {needsPin ? "Set a PIN before sharing, or let clients in with the album ID and shoot date. " : null}
          {setup}
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" onClick={() => onSettings()}>
          <Settings2 className="size-4" aria-hidden /> Gallery settings
        </Button>
        {next}
      </div>
    </Panel>
  );
}

/** The links and poster the studio sends out, and stopping sharing. */
function Sharing({ g, orderId }: { g: S["GalleryOut"]; orderId: string }) {
  const save = useSaveGallery(orderId);
  const qc = useQueryClient();
  return (
    <Panel className="space-y-4">
      <ul className="grid gap-3 sm:grid-cols-3">
        <li className="space-y-1.5">
          <Button variant="outline" className="w-full" onClick={() => copy(g.view_link, "View-only link")}>
            <Copy className="size-4" aria-hidden /> View-only link
          </Button>
          <p className="text-ink-muted text-caption">Shows the photos. Nobody can choose with it.</p>
        </li>
        <li className="space-y-1.5">
          <Button variant="outline" className="w-full" onClick={() => copy(g.guest_link, "Guest link")}>
            <Copy className="size-4" aria-hidden /> Guest link
          </Button>
          <p className="text-ink-muted text-caption">
            Guests find their photos with a selfie. Event code{" "}
            <span className="text-ink font-medium tracking-wider tabular-nums">{g.guest_code}</span>.
          </p>
        </li>
        <li className="space-y-1.5">
          <Link
            href={`/bookings/${orderId}/poster`}
            className={buttonVariants({ variant: "outline", className: "w-full" })}
          >
            QR poster
          </Link>
          <p className="text-ink-muted text-caption">Print for the venue. Opens the guest link.</p>
        </li>
      </ul>
      {g.guest_search ? (
        <section aria-label="Guest selfie search" className="border-line space-y-3 border-t pt-4">
          <StatGroup columns={3}>
            <Stat label="Shared photos scanned" value={g.guest_search.photos_indexed} />
            <Stat label="Guests who searched" value={g.guest_search.guests_searched} />
            <Stat label="Guests with strong or confirmed matches" value={g.guest_search.guests_matched} />
          </StatGroup>
          <Button variant="outline" size="sm" onClick={() => qc.invalidateQueries({ queryKey: galleryKeys.gallery(orderId) })}>
            <RefreshCw aria-hidden="true" /> Refresh guest search counts
          </Button>
        </section>
      ) : null}
      <div className="border-line flex flex-wrap items-center justify-between gap-3 border-t pt-4">
        <p className="text-ink-soft text-sm">
          To let the family choose photos, send each person their own link in Album selection.
        </p>
        {g.published ? (
          <Button variant="outline" onClick={() => save({ published: false }, "Gallery hidden")}>
            Stop sharing the gallery
          </Button>
        ) : null}
      </div>
    </Panel>
  );
}

function Selectors({
  g,
  orderId,
  clientPhone,
  secondPhone,
}: {
  g: S["GalleryOut"];
  orderId: string;
  clientPhone: string | null;
  /** The couple's second mobile, if the booking has one. */
  secondPhone?: string | null;
}) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [adding, setAdding] = useState(false);
  const refresh = (data: S["GalleryOut"]) => qc.setQueryData(galleryKeys.gallery(orderId), data);

  async function add() {
    try {
      refresh(
        await call(
          api.POST("/api/v1/galleries/orders/{order_id}/selectors", {
            params: { path: { order_id: orderId } },
            body: { name, phone: phone || null, can_see_others: false, color: "#8a5d00" },
          }),
        ),
      );
      setName("");
      setPhone("");
      setAdding(false);
      toast.success("Added");
    } catch (e) {
      toast.error(e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : "Couldn't add.");
    }
  }
  async function act(s: S["SelectorOut"], kind: "reset" | "remove" | "reopen") {
    try {
      const path = { order_id: orderId, selector_id: s.id };
      if (kind === "reset")
        refresh(
          await call(
            api.POST("/api/v1/galleries/orders/{order_id}/selectors/{selector_id}/reset-link", {
              params: { path },
            }),
          ),
        );
      if (kind === "remove")
        refresh(
          await call(
            api.DELETE("/api/v1/galleries/orders/{order_id}/selectors/{selector_id}", { params: { path } }),
          ),
        );
      if (kind === "reopen")
        refresh(
          await call(
            api.PUT("/api/v1/galleries/orders/{order_id}/selectors/{selector_id}", {
              params: { path, query: { reopen: true } },
              body: {
                name: s.name,
                phone: s.phone,
                pick_limit: s.pick_limit,
                can_see_others: s.can_see_others,
                color: s.color,
              },
            }),
          ),
        );
      toast.success(
        kind === "reset"
          ? "New link made; the old one stopped working"
          : kind === "remove"
            ? "Removed"
            : "Selection reopened",
      );
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't update.");
    }
  }

  const message = (link: string) => selectionMessage(g, link);
  const couple = g.selectors.find((s) => s.is_primary);

  return (
    <Panel flush>
      {couple ? (
        <div className="border-line bg-champagne-subtle flex flex-wrap items-center justify-between gap-3 rounded-t-2xl border-b px-5 py-4 sm:px-6">
          <div className="min-w-0">
            <p className="text-ink font-medium">Couple&apos;s selection link</p>
            <p className="text-ink-soft text-sm">Family members below get their own links.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => copy(couple.link, "Selection link")}>
              <Copy className="size-4" aria-hidden /> Copy selection link
            </Button>
            <a
              className={buttonVariants({ variant: "outline" })}
              target="_blank"
              rel="noopener noreferrer"
              href={wa(couple.phone ?? clientPhone, message(couple.link))}
            >
              <MessageCircle className="size-4" aria-hidden /> Send on WhatsApp
            </a>
            {secondPhone ? (
              <a
                className={buttonVariants({ variant: "outline" })}
                target="_blank"
                rel="noopener noreferrer"
                href={wa(secondPhone, message(couple.link))}
              >
                <MessageCircle className="size-4" aria-hidden /> Send to second number
              </a>
            ) : null}
          </div>
        </div>
      ) : null}
      <ul className="divide-line divide-y">
        {g.selectors.map((s) => (
          <li
            key={s.id}
            className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-5 py-4 sm:px-6"
          >
            <div className="min-w-0">
              <p className="text-ink flex items-center gap-2 font-medium">
                <span
                  className="inline-block size-2.5 rounded-full"
                  style={{ background: s.color }}
                  aria-hidden
                />
                {s.name}
                {s.is_primary ? <Badge variant="neutral">Couple</Badge> : null}
              </p>
              <p className="text-ink-soft text-sm">
                {s.selected} selected, {s.important} important, {s.removed} removed
                {s.submitted_at
                  ? `. Submitted ${formatDate(s.submitted_at)}`
                  : s.last_seen_at
                    ? `. Last seen ${formatDate(s.last_seen_at)}`
                    : ". Not opened yet"}
              </p>
            </div>
            <div className="flex items-center gap-1">
              {s.is_primary ? null : (
                <a
                  className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "text-success")}
                  aria-label={`Send ${s.name}'s selection link on WhatsApp`}
                  target="_blank"
                  rel="noopener noreferrer"
                  href={wa(s.phone, message(s.link))}
                >
                  <MessageCircle className="size-3.5" aria-hidden /> WhatsApp
                </a>
              )}
              <RowActions
                label={`Actions for ${s.name}`}
                actions={[
                  {
                    label: "Copy link",
                    onSelect: () => copy(s.link, "Selection link"),
                    hidden: s.is_primary,
                  },
                  { label: "Reopen selection", onSelect: () => act(s, "reopen"), hidden: !s.submitted_at },
                  { label: "New link", onSelect: () => act(s, "reset") },
                  {
                    label: "Remove",
                    onSelect: () => act(s, "remove"),
                    destructive: true,
                    hidden: s.is_primary,
                  },
                ]}
              />
            </div>
          </li>
        ))}
      </ul>
      <div className="border-line border-t px-5 py-3 sm:px-6">
        <Button variant="ghost" size="sm" onClick={() => setAdding(true)}>
          <UserPlus className="size-4" aria-hidden /> Add a family member
        </Button>
      </div>
      <Dialog open={adding} onOpenChange={setAdding}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add a family member</DialogTitle>
            <DialogDescription>
              They get their own selection link, so their picks stay separate.
            </DialogDescription>
          </DialogHeader>
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              void add();
            }}
          >
            <div className="space-y-1.5">
              <Label required htmlFor="sel-name">
                Name
              </Label>
              <Input
                id="sel-name"
                placeholder="e.g. Bride's mother"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="sel-phone">Mobile (optional)</Label>
              <PhoneInput id="sel-phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setAdding(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={!name.trim()}>
                Add
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </Panel>
  );
}

function People({ orderId, enabled }: { orderId: string; enabled: boolean }) {
  const qc = useQueryClient();
  const people = usePeople(orderId, enabled);
  const [busy, setBusy] = useState(false);
  if (!enabled)
    return (
      <EmptyState
        title="Selfie search is off"
        body="Turn on selfie search in Gallery settings, under Guest selfie search, to group photos by person."
      />
    );
  async function refresh() {
    setBusy(true);
    try {
      qc.setQueryData(
        galleryKeys.people(orderId),
        await call(
          api.POST("/api/v1/galleries/orders/{order_id}/people/refresh", {
            params: { path: { order_id: orderId } },
          }),
        ),
      );
    } finally {
      setBusy(false);
    }
  }
  async function change(id: string, body: S["PersonIn"], done: string) {
    await call(
      api.PATCH("/api/v1/galleries/orders/{order_id}/people/{person_id}", {
        params: { path: { order_id: orderId, person_id: id } },
        body,
      }),
    );
    await qc.invalidateQueries({ queryKey: galleryKeys.people(orderId) });
    toast.success(done);
  }
  return (
    <Panel className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-ink-soft text-sm">
          Faces grouped across this event only. Name people to find them later, and mark the couple and close
          family as VIP so they are listed first.
        </p>
        <Button variant="outline" size="sm" disabled={busy} onClick={refresh}>
          <RefreshCw className="size-3.5" aria-hidden /> {busy ? "Grouping…" : "Update people"}
        </Button>
      </div>
      {people.data && people.data.length === 0 ? (
        <p className="text-ink-soft text-sm">No people found yet. Upload photos, then update.</p>
      ) : null}
      {/* No face pictures in the studio app: people are listed by number and photo count. */}
      <ul className="divide-line divide-y">
        {(people.data ?? []).map((p, i) => (
          <li key={p.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2.5">
            <span className="text-ink w-20 text-sm font-medium">Person {i + 1}</span>
            <Input
              aria-label="Name"
              defaultValue={p.name ?? ""}
              placeholder="e.g. Bride's sister"
              className="h-9 max-w-xs flex-1 text-sm"
              onBlur={(e) =>
                e.target.value !== (p.name ?? "") &&
                void change(p.id, { name: e.target.value || null }, "Name saved")
              }
            />
            <span className="text-ink-muted text-caption tabular-nums">
              {p.photo_count} {p.photo_count === 1 ? "photo" : "photos"}
            </span>
            <Button
              variant={p.is_vip ? "default" : "outline"}
              size="sm"
              aria-pressed={p.is_vip}
              onClick={() =>
                void change(p.id, { is_vip: !p.is_vip }, p.is_vip ? "No longer VIP" : "Marked as VIP")
              }
            >
              <Star className={cn("size-3.5", p.is_vip && "fill-current")} aria-hidden />
              VIP
            </Button>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

/** Shows the face region of a photo by scaling the image so the box fills the square. */
export function FaceCrop({ url, box }: { url: string | null; box: number[] | null }) {
  if (!url || !box) return <div className="bg-line aspect-square rounded-full" />;
  const [x, y, w, h] = box;
  const size = Math.max(w, h) * 1.4;
  const scale = 100 / (size * 100);
  return (
    // clip-path as well as overflow: a scaled, absolutely placed image can escape a rounded
    // overflow clip while it is composited, showing as a square behind the circle.
    <div className="bg-line relative isolate aspect-square overflow-hidden rounded-full select-none [clip-path:circle(50%)]">
      {/* eslint-disable-next-line @next/next/no-img-element -- signed image URL */}
      <img
        decoding="async"
        src={url}
        alt=""
        loading="lazy"
        draggable={false}
        className="absolute max-w-none"
        style={{
          width: `${scale * 100}%`,
          left: `${-(x + w / 2 - size / 2) * scale * 100}%`,
          top: `${-(y + h / 2 - size / 2) * scale * 100}%`,
        }}
      />
    </div>
  );
}

function Insights({ orderId }: { orderId: string }) {
  const q = useInsights(orderId);
  if (q.isPending) return <RowsSkeleton rows={1} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const d = q.data;
  const stats: [string, number][] = [
    ["Gallery opens", d.views],
    ["Different visitors", d.unique_viewers],
    ["Downloads", d.downloads],
    ["Guests joined", d.guests_joined],
    ["Guests matched", d.guests_matched],
    ["Sent on WhatsApp", d.guests_delivered],
  ];
  return (
    <div className="space-y-3">
      <StatGroup className="sm:grid-cols-3">
        {stats.map(([k, v]) => (
          <Stat key={k} label={k} value={v} />
        ))}
      </StatGroup>
      {d.most_loved.length ? (
        <Panel flush>
          <h3 className="text-ink text-subsection px-5 pt-4 font-semibold sm:px-6">Most loved photos</h3>
          <p className="text-ink-soft px-5 pb-2 text-sm sm:px-6">
            From the family&apos;s picks and comments and everyone&apos;s downloads. Good candidates for the
            album cover.
          </p>
          <table className="w-full text-sm">
            <thead className="text-ink-soft border-line border-y text-left">
              <tr>
                <th className="py-2 pl-5 font-medium sm:pl-6">Photo</th>
                <th className="py-2 font-medium">Important</th>
                <th className="py-2 font-medium">Selected</th>
                <th className="py-2 font-medium">Comments</th>
                <th className="py-2 pr-5 font-medium sm:pr-6">Downloads</th>
              </tr>
            </thead>
            <tbody className="divide-line divide-y">
              {d.most_loved.map((r) => (
                <tr key={r.photo_id}>
                  <td className="text-ink py-2.5 pl-5 font-medium sm:pl-6">{r.filename}</td>
                  <td className="tabular-nums">{r.important}</td>
                  <td className="tabular-nums">{r.selected}</td>
                  <td className="tabular-nums">{r.comments}</td>
                  <td className="pr-5 tabular-nums sm:pr-6">{r.downloads}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      ) : null}
      {d.recent.length ? (
        <details className="text-sm">
          <summary className="text-ink-soft hover:text-ink cursor-pointer">Who opened or downloaded</summary>
          <Panel flush className="mt-2">
            <ul className="divide-line divide-y">
              {d.recent.map((r, i) => (
                <li key={i} className="px-5 py-2.5 sm:px-6">
                  <span className="text-ink text-base tabular-nums">{formatDate(r.when)}</span>{" "}
                  <span className="text-ink">{r.who}</span>{" "}
                  <span className="text-ink-soft">
                    {r.kind === "download" ? `downloaded ${r.count}` : "opened the gallery"}
                  </span>
                </li>
              ))}
            </ul>
          </Panel>
        </details>
      ) : null}
    </div>
  );
}

function Downloads({ orderId }: { orderId: string }) {
  return (
    <Panel flush>
      <ul className="divide-line divide-y text-sm">
        <li className="flex flex-wrap items-center justify-between gap-3 px-5 py-3 sm:px-6">
          <span className="text-ink-soft">Picks by every selector, for album design.</span>
          <span className="flex flex-wrap gap-2">
            <a
              href={`/api/v1/galleries/orders/${orderId}/report`}
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              Selection report (PDF)
            </a>
            <a
              href={`/api/v1/exports/orders/${orderId}/selections.xlsx`}
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              Selections (Excel)
            </a>
          </span>
        </li>
        <li className="flex flex-wrap items-center justify-between gap-3 px-5 py-3 sm:px-6">
          <span className="text-ink-soft">Who opened the gallery and when.</span>
          <a
            href={`/api/v1/exports/orders/${orderId}/views.xlsx`}
            className={buttonVariants({ variant: "outline", size: "sm" })}
          >
            Views (Excel)
          </a>
        </li>
      </ul>
    </Panel>
  );
}

type StepId = "share" | "selection" | "picks";

/**
 * The booking's gallery tab. A status bar on top says where the gallery stands and holds the one next
 * action; every setting lives in the Gallery settings side panel. Below, the work in the order a studio
 * does it, as steps that open in place:
 * 1. Sharing: the view-only and guest links, the QR poster
 * 2. Album selection: who is choosing (personal links) and their progress
 * 3. Picks and download: everyone's marks as counts, the Drive copy and reports
 * Insights (numbers and people found) stay on their own tab.
 */
export function StudioGalleryPanel({
  orderId,
  clientPhone,
  secondPhone,
  view,
  focus,
}: {
  orderId: string;
  clientPhone: string | null;
  /** The couple's second mobile, if the booking has one. */
  secondPhone?: string | null;
  view: "gallery" | "insights";
  /** A step to open first, or "access" for the settings (from the address); otherwise the next step. */
  focus?: string | null;
}) {
  const can = useCan();
  const gallery = useGallery(orderId, view === "gallery");
  const picks = usePicks(orderId);
  if (!can("media.manage")) return null;
  if (gallery.isPending) return <RowsSkeleton rows={4} />;
  if (gallery.isError) return <ErrorState error={gallery.error} onRetry={() => gallery.refetch()} />;
  const g = gallery.data;

  if (view === "insights")
    return (
      <div className="space-y-section">
        <Section
          icon={ChartColumn}
          id="g-insights"
          title="Insights"
          description="How the gallery is being used."
        >
          <Insights orderId={orderId} />
        </Section>
        <Section icon={ScanFace} id="g-people" title="People" description="Faces found across the photos.">
          <People orderId={orderId} enabled={g.ai_enabled} />
        </Section>
      </div>
    );

  return (
    <GalleryFlow
      g={g}
      orderId={orderId}
      clientPhone={clientPhone}
      secondPhone={secondPhone}
      picks={picks}
      focus={focus}
    />
  );
}

function GalleryFlow({
  g,
  orderId,
  clientPhone,
  secondPhone,
  picks,
  focus,
}: {
  g: S["GalleryOut"];
  orderId: string;
  clientPhone: string | null;
  /** The couple's second mobile, if the booking has one. */
  secondPhone?: string | null;
  picks: ReturnType<typeof usePicks>;
  focus?: string | null;
}) {
  const can = useCan();
  const submitted = g.selectors.filter((x) => x.submitted_at).length;
  const counts = picks.data ? pickCounts(picks.data) : null;
  const done: Record<StepId, boolean> = {
    share: g.published,
    selection: g.selectors.length > 0 && submitted === g.selectors.length,
    picks: g.drive_export_urls.length > 0,
  };
  const order: StepId[] = ["share", "selection", "picks"];
  const next = order.find((id) => !done[id]) ?? "picks";
  const first = order.includes(focus as StepId) ? (focus as StepId) : next;
  const [open, setOpen] = useState<Set<StepId>>(() => new Set([first]));
  const [settingsOpen, setSettingsOpen] = useState(focus === "access");
  const [group, setGroup] = useState<SettingsGroup | null>(focus === "access" ? "access" : null);
  const toggle = (id: StepId) =>
    setOpen((cur) => {
      const out = new Set(cur);
      if (out.has(id)) out.delete(id);
      else out.add(id);
      return out;
    });
  const state = (id: StepId) => (done[id] ? "done" : id === next ? "next" : "waiting");
  function openSettings(at?: SettingsGroup) {
    setGroup(at ?? (g.access_mode === "pin" && !g.pin_set ? "access" : null));
    setSettingsOpen(true);
  }

  const summaries: Record<StepId, string> = {
    share: g.published
      ? `Shared, ${g.photo_count} photos. Links work until ${formatDate(g.expires_at)}.`
      : `Not shared yet. ${g.photo_count} photos ready.`,
    selection:
      g.selectors.length === 0
        ? "Nobody is choosing yet. Add the couple and family."
        : `${submitted} of ${g.selectors.length} submitted` +
          (g.selection_deadline ? `, closes ${formatDate(g.selection_deadline)}` : "") +
          (g.pick_limit ? `, up to ${g.pick_limit} each` : ""),
    picks: counts
      ? `${counts.important} important, ${counts.selected} selected, ${counts.comments} with comments` +
        (g.drive_export_urls.length ? ". Copied to Drive." : "")
      : "Counts appear as soon as anyone starts choosing.",
  };

  return (
    <div className="space-y-3">
      <GalleryStatus g={g} orderId={orderId} clientPhone={clientPhone} onSettings={openSettings} />
      <GallerySettingsSheet
        g={g}
        orderId={orderId}
        open={settingsOpen}
        onOpenChange={setSettingsOpen}
        group={group}
        onGroupChange={setGroup}
      />
      <FlowStep
        id="gallery"
        number={1}
        title="Sharing"
        summary={summaries.share}
        state={state("share")}
        open={open.has("share")}
        onToggle={() => toggle("share")}
      >
        <Sharing g={g} orderId={orderId} />
      </FlowStep>
      <FlowStep
        id="selection"
        number={2}
        title="Album selection"
        summary={summaries.selection}
        state={state("selection")}
        open={open.has("selection")}
        onToggle={() => toggle("selection")}
      >
        <SelectionProgress g={g} picks={picks.data} />
        <Selectors g={g} orderId={orderId} clientPhone={clientPhone} secondPhone={secondPhone} />
        <p className="text-ink-muted text-caption">
          Pick limit, deadline and reminders:{" "}
          <button
            type="button"
            className="text-burgundy underline-offset-2 hover:underline"
            onClick={() => openSettings("selection")}
          >
            change selection rules
          </button>
        </p>
      </FlowStep>
      <FlowStep
        id="picks"
        number={3}
        title="Picks and download"
        summary={summaries.picks}
        state={state("picks")}
        open={open.has("picks")}
        onToggle={() => toggle("picks")}
      >
        <MergedPicks
          orderId={orderId}
          picks={picks}
          driveUrls={g.drive_export_urls}
          canExport={can("media.manage")}
        />
        <div className="space-y-2">
          <h4 className="text-ink text-subsection font-semibold">Reports</h4>
          <Downloads orderId={orderId} />
        </div>
      </FlowStep>
    </div>
  );
}
