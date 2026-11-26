"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  ChartColumn,
  Copy,
  Download,
  Eye,
  KeyRound,
  MessageCircle,
  RefreshCw,
  ScanFace,
  ShieldCheck,
  Sparkles,
  Star,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";
import { themeSwatch } from "./client/shared";

import { Panel, Section } from "@/components/layout/page";
import { DateTimePicker } from "@/components/shared/date-picker";
import { FlowStep } from "@/components/shared/flow-step";
import { RowActions } from "@/components/shared/row-actions";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { useCan } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { PhoneInput } from "@/components/shared/phone-input";

import { galleryKeys, THEMES, useGallery, useInsights, usePeople, useUpdateGallery } from "./api";
import { MergedPicks, pickCounts, SelectionProgress, usePicks } from "./selection-panel";

function copy(text: string, what: string) {
  void navigator.clipboard.writeText(text).then(() => toast.success(`${what} copied`));
}

function wa(phone: string | null | undefined, text: string) {
  return `https://wa.me/${(phone ?? "").replace(/\D/g, "")}?text=${encodeURIComponent(text)}`;
}

function Toggle({
  label,
  help,
  checked,
  onChange,
}: {
  label: string;
  help?: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <label className="flex items-start gap-2.5 text-sm">
      <Checkbox checked={checked} onCheckedChange={(v) => onChange(Boolean(v))} className="mt-0.5" />
      <span>
        <span className="text-ink">{label}</span>
        {help ? <span className="text-ink-muted text-caption mt-0.5 block">{help}</span> : null}
      </span>
    </label>
  );
}

/** Saves gallery settings and reports the result as a toast. */
function useSaveGallery(orderId: string) {
  const update = useUpdateGallery(orderId);
  return async function save(body: Partial<S["GallerySettingsIn"]>, done?: string) {
    try {
      await update.mutateAsync(body);
      if (done) toast.success(done);
    } catch (e) {
      toast.error(
        e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : "Couldn't save.",
      );
    }
  };
}

/** Share or stop sharing, plus the links and poster the studio sends out. */
function Sharing({ g, orderId }: { g: S["GalleryOut"]; orderId: string }) {
  const save = useSaveGallery(orderId);
  const needsPin = !g.published && g.access_mode === "pin" && !g.pin_set;
  return (
    <Panel className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={g.published ? "success" : "neutral"}>
              {g.published ? "Shared" : "Not shared yet"}
            </Badge>
            <span className="text-ink-soft text-sm">{g.photo_count} photos</span>
          </div>
          <p className="text-ink-soft text-sm">
            {g.access_mode === "pin"
              ? g.pin_set
                ? "The couple opens it with the PIN from step 1."
                : ""
              : "The couple opens it with the album ID and shoot date (step 1)."}{" "}
            Links work until {formatDate(g.expires_at)}.
          </p>
          {needsPin ? (
            <p className="text-warning text-sm">
              Set a PIN in step 1 before sharing, or switch to album ID and shoot date there.
            </p>
          ) : null}
        </div>
        <Button
          variant={g.published ? "outline" : "default"}
          disabled={needsPin}
          onClick={() => save({ published: !g.published }, g.published ? "Gallery hidden" : "Gallery shared")}
        >
          {g.published ? "Stop sharing the gallery" : "Share the gallery"}
        </Button>
      </div>
      <div className="border-line space-y-3 border-t pt-5">
        <div className="bg-champagne-subtle text-ink rounded-lg px-4 py-3 text-sm">
          <span className="font-semibold">To let the family choose photos,</span> send each person their own
          selection link in <span className="font-medium">Album selection</span> (step 3). The links here only
          show photos.
        </div>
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
              Guests find the photos they are in with a selfie. Their event code is{" "}
              <span className="text-ink font-medium tracking-wider tabular-nums">{g.guest_code}</span> (also
              on the QR poster).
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
      </div>
      <div className="border-line border-t pt-5">
        <Toggle
          label="Delivered: lock uploads"
          help="Photographers and editors can no longer add photos to this booking. Owners and managers still can."
          checked={g.uploads_locked}
          onChange={(v) => save({ uploads_locked: v }, v ? "Uploads locked" : "Uploads open again")}
        />
      </div>
    </Panel>
  );
}

/** How clients open the gallery and what viewers and guests may do. */
/** One topic of the Access tab, as its own card with a short heading and a line of help. */
function AccessCard({
  icon: Icon,
  title,
  help,
  children,
}: {
  icon: LucideIcon;
  title: string;
  help: string;
  children: ReactNode;
}) {
  return (
    <Panel className="space-y-4">
      <div className="flex items-start gap-3">
        <span
          aria-hidden
          className="bg-champagne-subtle text-burgundy flex size-8 shrink-0 items-center justify-center rounded-lg"
        >
          <Icon className="size-4" />
        </span>
        <div>
          <h3 className="text-ink text-subsection font-semibold">{title}</h3>
          <p className="text-ink-soft text-sm">{help}</p>
        </div>
      </div>
      <div className="space-y-4">{children}</div>
    </Panel>
  );
}

/** Access tab: how people get in, what they see, what they can take away, protection, extras. */
function Access({ g, orderId }: { g: S["GalleryOut"]; orderId: string }) {
  const save = useSaveGallery(orderId);
  const [pin, setPin] = useState("");
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <AccessCard
        icon={KeyRound}
        title="How clients get in"
        help="The couple and family open the gallery with this."
      >
        <div className="space-y-1.5">
          <Label htmlFor="g-access">Clients open it with</Label>
          <NativeSelect
            id="g-access"
            value={g.access_mode}
            onChange={(e) => save({ access_mode: e.target.value as S["AccessMode"] })}
          >
            <option value="pin">A PIN</option>
            <option value="album_date">Album ID and shoot date</option>
          </NativeSelect>
        </div>
        {g.access_mode === "pin" ? (
          <div className="flex items-end gap-2">
            <div className="flex-1 space-y-1.5">
              <Label htmlFor="g-pin">{g.pin_set ? "Change PIN (6 digits)" : "Set a PIN (6 digits)"}</Label>
              <Input
                id="g-pin"
                inputMode="numeric"
                value={pin}
                onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
                maxLength={6}
                placeholder="e.g. 482915"
              />
            </div>
            <Button
              variant="outline"
              disabled={pin.length !== 6}
              onClick={() => save({ pin }, "PIN saved").then(() => setPin(""))}
            >
              Save PIN
            </Button>
          </div>
        ) : (
          <p className="text-ink-soft text-sm">
            Album ID: <span className="text-ink font-medium">{g.album_id}</span>, with the date of the first
            function. Share the album ID separately from the link.
          </p>
        )}
        {g.access_mode === "pin" ? (
          <p className="text-ink-muted text-caption">{g.pin_set ? "A PIN is set." : "No PIN set yet."}</p>
        ) : null}
      </AccessCard>

      <AccessCard icon={Eye} title="What people see" help="Who sees which photos, and how the gallery looks.">
        <div className="space-y-1.5">
          <Label htmlFor="g-visibility">Who sees what</Label>
          <NativeSelect
            id="g-visibility"
            value={g.visibility}
            onChange={(e) => save({ visibility: e.target.value as S["Visibility"] })}
          >
            <option value="private">Everyone with access sees all photos</option>
            <option value="face_only">Guests see only photos they appear in</option>
          </NativeSelect>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="g-theme">Theme</Label>
          <div className="flex items-center gap-2">
            <NativeSelect
              id="g-theme"
              value={g.theme}
              onChange={(e) => save({ theme: e.target.value as S["Theme"] })}
            >
              {THEMES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </NativeSelect>
            {/* The theme's own colours (studio-chosen content), so the studio sees it before sharing. */}
            <span aria-hidden className="border-line flex h-10 shrink-0 overflow-hidden rounded-lg border">
              {themeSwatch(g.theme).map((c, i) => (
                <span key={i} className="w-5" style={{ background: c }} />
              ))}
            </span>
          </div>
        </div>
        <Toggle
          label="Show the best photos first"
          help="Sharper photos lead each folder, and the family's favourites show in a highlights strip at the top."
          checked={g.best_first}
          onChange={(v) => save({ best_first: v }, v ? "Best photos first" : "Photos in upload order")}
        />
      </AccessCard>

      <AccessCard
        icon={Download}
        title="Downloads"
        help="What the family and guests can save to their phones."
      >
        <Toggle
          label="Couple and family can download full-size"
          checked={g.client_downloads}
          onChange={(v) => save({ client_downloads: v })}
        />
        <Toggle
          label="Guests can download (2048 px)"
          checked={g.guest_downloads}
          onChange={(v) => save({ guest_downloads: v })}
        />
      </AccessCard>

      <AccessCard icon={ShieldCheck} title="Protection" help="Make copying the photos harder.">
        <Toggle
          label="Watermark for viewers and guests"
          checked={g.watermark}
          onChange={(v) => save({ watermark: v })}
        />
        <Toggle
          label="Discourage screenshots"
          help="Blocks right-click and blurs the photo when the window loses focus. Phones can't fully prevent screenshots."
          checked={g.screenshot_protection}
          onChange={(v) => save({ screenshot_protection: v })}
        />
      </AccessCard>

      <AccessCard icon={Sparkles} title="Guests" help="Let guests find their own photos with a selfie.">
        <Toggle
          label="Selfie photo search for guests"
          help={
            g.ai_enabled
              ? "On for this event."
              : "Uses one AI event from your plan. Turn it on before uploading for the best small-face matches."
          }
          checked={g.ai_enabled}
          onChange={(v) => v && save({ ai_enabled: true }, "Selfie search is on")}
        />
        <Toggle
          label="List on your studio QR"
          help={
            g.ai_enabled
              ? "Guests who scan your studio QR find this event by typing the couple's name, while it is shared."
              : "Turn on selfie search first; only events with it appear on the studio QR."
          }
          checked={g.on_studio_qr}
          onChange={(v) =>
            save({ on_studio_qr: v }, v ? "Listed on your studio QR" : "Removed from your studio QR")
          }
        />
      </AccessCard>
    </div>
  );
}

/** Album selection rules: open or closed, pick limit, deadline, reminders. */
function SelectionRules({ g, orderId }: { g: S["GalleryOut"]; orderId: string }) {
  const save = useSaveGallery(orderId);
  const [limit, setLimit] = useState(g.pick_limit ? String(g.pick_limit) : "");
  const [deadline, setDeadline] = useState(g.selection_deadline ? g.selection_deadline.slice(0, 16) : "");
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-x-8 gap-y-3">
        <Toggle
          label="Album selection is open"
          checked={g.selection_enabled}
          onChange={(v) => save({ selection_enabled: v })}
        />
        <Toggle
          label="WhatsApp reminders until they submit (up to 5, spread over 3 weeks)"
          checked={g.daily_reminders}
          onChange={(v) => save({ daily_reminders: v })}
        />
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="g-limit">Pick limit</Label>
          <div className="flex gap-2">
            <Input
              id="g-limit"
              inputMode="numeric"
              placeholder="No limit"
              value={limit}
              onChange={(e) => setLimit(e.target.value.replace(/\D/g, ""))}
            />
            <Button
              variant="outline"
              onClick={() =>
                save(limit ? { pick_limit: Number(limit) } : { clear_pick_limit: true }, "Pick limit saved")
              }
            >
              Save
            </Button>
          </div>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="g-deadline">Selection closes</Label>
          <div className="flex gap-2">
            <DateTimePicker
              id="g-deadline"
              value={deadline}
              onChange={setDeadline}
              timeLabel="Selection closes at"
              placeholder="No deadline"
            />
            <Button
              variant="outline"
              onClick={() =>
                save(
                  deadline
                    ? { selection_deadline: new Date(deadline).toISOString() }
                    : { clear_deadline: true },
                  "Deadline saved",
                )
              }
            >
              Save
            </Button>
          </div>
        </div>
      </div>
    </div>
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

  const message = (link: string) =>
    `Your photos from ${g.title} are ready to choose: ${link}${g.access_mode === "pin" ? " (we'll share the PIN separately)" : ""}`;
  const couple = g.selectors.find((s) => s.is_primary);

  return (
    <Panel flush>
      {couple ? (
        <div className="border-line bg-champagne-subtle flex flex-wrap items-center justify-between gap-3 rounded-t-2xl border-b px-5 py-4 sm:px-6">
          <div className="min-w-0">
            <p className="text-ink font-medium">Couple&apos;s selection link</p>
            <p className="text-ink-soft text-sm">
              Opens the gallery for {couple.name} to pick Selected, Important and Remove. Family members below
              get their own links, so everyone&apos;s picks stay separate.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => copy(couple.link, "Selection link")}>
              <Copy className="size-4" aria-hidden /> Copy selection link
            </Button>
            <a
              className={buttonVariants()}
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
                <>
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-label={`Copy ${s.name}'s selection link`}
                    onClick={() => copy(s.link, "Selection link")}
                  >
                    <Copy className="size-3.5" aria-hidden /> Copy link
                  </Button>
                  <a
                    className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "text-success")}
                    aria-label={`Send ${s.name}'s selection link on WhatsApp`}
                    target="_blank"
                    rel="noopener noreferrer"
                    href={wa(s.phone, message(s.link))}
                  >
                    <MessageCircle className="size-3.5" aria-hidden /> WhatsApp
                  </a>
                </>
              )}
              <RowActions
                label={`Actions for ${s.name}`}
                actions={[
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
      <div className="border-line bg-surface-sunken/50 flex flex-wrap items-end gap-3 border-t px-5 py-4 sm:px-6">
        <div className="space-y-1.5">
          <Label required htmlFor="sel-name">
            Add a family selector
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
        <Button variant="outline" disabled={!name.trim()} onClick={add}>
          Add selector
        </Button>
      </div>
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
        body="Turn on selfie search under Access and protection to group photos by person."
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

type StepId = "access" | "share" | "selection" | "picks";

/**
 * The booking page's gallery work in the order a studio does it, as steps that open in place:
 * 1. Access and protection: how people get in, what they see and download, selfie search
 * 2. Sharing: publish the gallery, view-only and guest links, the QR poster
 * 3. Album selection: the rules, who is choosing (personal links) and their progress
 * 4. Picks and download: everyone's marks as counts, the Drive copy and reports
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
  /** A step to open first (from the address, e.g. a notification); otherwise the next step. */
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
    access: g.access_mode !== "pin" || g.pin_set,
    share: g.published,
    selection: g.selectors.length > 0 && submitted === g.selectors.length,
    picks: g.drive_export_urls.length > 0,
  };
  const order: StepId[] = ["access", "share", "selection", "picks"];
  const next = order.find((id) => !done[id]) ?? "picks";
  const first = order.includes(focus as StepId) ? (focus as StepId) : next;
  const [open, setOpen] = useState<Set<StepId>>(() => new Set([first]));
  const toggle = (id: StepId) =>
    setOpen((cur) => {
      const out = new Set(cur);
      if (out.has(id)) out.delete(id);
      else out.add(id);
      return out;
    });
  const state = (id: StepId) => (done[id] ? "done" : id === next ? "next" : "waiting");

  const downloads = g.client_downloads || g.guest_downloads ? "downloads on" : "downloads off";
  const summaries: Record<StepId, string> = {
    access: [
      g.access_mode === "pin" ? (g.pin_set ? "PIN set" : "PIN not set yet") : "Album ID and shoot date",
      g.watermark ? "watermarked" : "no watermark",
      downloads,
      g.ai_enabled ? "selfie search on" : "selfie search off",
    ].join(", "),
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
      <FlowStep
        id="access"
        number={1}
        title="Access and protection"
        summary={summaries.access}
        state={state("access")}
        open={open.has("access")}
        onToggle={() => toggle("access")}
      >
        <Access g={g} orderId={orderId} />
      </FlowStep>
      <FlowStep
        id="gallery"
        number={2}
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
        number={3}
        title="Album selection"
        summary={summaries.selection}
        state={state("selection")}
        open={open.has("selection")}
        onToggle={() => toggle("selection")}
      >
        <SelectionProgress g={g} picks={picks.data} />
        <Panel>
          <SelectionRules g={g} orderId={orderId} />
        </Panel>
        <Selectors g={g} orderId={orderId} clientPhone={clientPhone} secondPhone={secondPhone} />
      </FlowStep>
      <FlowStep
        id="picks"
        number={4}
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
