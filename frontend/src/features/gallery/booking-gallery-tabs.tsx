"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  ChartColumn,
  Eye,
  Heart,
  Link2,
  QrCode,
  RefreshCw,
  ScanFace,
  Star,
  UserPlus,
  Users,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { RowActions } from "@/components/shared/row-actions";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { TONE_TILE, type Tone } from "@/components/shared/tone";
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
import { showError } from "@/lib/notify";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { PhoneInput } from "@/components/shared/phone-input";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

import { galleryKeys, useGallery, useInsights, usePeople } from "./api";
import { FIND_ME } from "./find-me";
import {
  AccessControl,
  FamilyDownloadsControl,
  FindMePageControl,
  FindMeSwitch,
  GrowthControl,
  GuestDownloadsControl,
  LookControl,
  PickRules,
  ProtectionControl,
  SelectionButtons,
  SettingsArea,
  summaries,
  useSaveGallery,
  VisibilityControl,
} from "./gallery-settings";
import { CullHandoff, cullPending, useCullHandoff } from "@/features/media/cull-handoff";

import { LinkCard } from "./link-card";
import { MergedPicks, SelectionProgress, usePicks } from "./selection-panel";
import { ShareLinkDialog, type ShareKind } from "./share-link-dialog";

type Props = {
  orderId: string;
  clientPhone: string | null;
  /** The couple's second mobile, if the booking has one. */
  secondPhone?: string | null;
  /** The booking page, for links such as the QR poster. */
  bookingUrl: string;
};

/** Loads the gallery for a tab; only people who manage media see these tabs. */
function useTabGallery(orderId: string) {
  const can = useCan();
  const gallery = useGallery(orderId, true);
  return { allowed: can("media.manage"), gallery };
}

function accessLine(g: S["GalleryOut"]): ReactNode {
  if (g.access_mode === "album_date")
    return (
      <>
        Opens with album ID <strong className="text-ink tabular-nums">{g.album_id}</strong> and the shoot
        date.
      </>
    );
  return g.pin_set ? "Opens with your PIN. Send the PIN separately." : "Set a PIN before sending.";
}

/**
 * The top of a tab: an icon tile in the flow's tone, the tab's title, where things stand in one
 * line, whether the links are live, and the one next action. Sits on the hero wash so it reads as
 * the tab's headline, apart from the link cards and settings below.
 */
function StatusCard({
  tone,
  icon: Icon,
  title,
  status,
  g,
  orderId,
  next,
}: {
  tone: Tone;
  icon: LucideIcon;
  title: string;
  status: ReactNode;
  g: S["GalleryOut"];
  orderId: string;
  next: ReactNode;
}) {
  const save = useSaveGallery(orderId);
  return (
    <div className="border-line bg-hero shadow-card relative flex flex-wrap items-center gap-4 overflow-hidden rounded-2xl border p-5 sm:p-6">
      <span aria-hidden className="rule-accent absolute inset-x-0 top-0 h-0.5" />
      <span
        aria-hidden
        className={cn("flex size-12 shrink-0 items-center justify-center rounded-2xl", TONE_TILE[tone])}
      >
        <Icon className="size-6" />
      </span>
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-ink text-section font-bold">{title}</h2>
          <Badge variant={g.published ? "success" : "neutral"}>
            {g.published ? "Links are live" : "Not shared yet"}
          </Badge>
        </div>
        <p className="text-ink-soft text-sm">{status}</p>
        <p className="text-ink-muted text-caption">
          {g.published
            ? `Sharing turns on every link of this booking. They work until ${formatDate(g.expires_at)}.`
            : "Sharing turns on every link of this booking: album selection, Spotlight and viewing."}
        </p>
      </div>
      <div className="flex flex-wrap gap-2 max-sm:w-full max-sm:[&>*]:flex-1">
        {g.published ? (
          <Button variant="outline" onClick={() => save({ published: false }, "Gallery hidden")}>
            Stop sharing the gallery
          </Button>
        ) : null}
        {next}
      </div>
    </div>
  );
}

/**
 * "Set a PIN" as the next step. On Album selection the PIN field is already on the page, so the
 * button takes you to it; on Spotlight it opens the access setting in a small dialog.
 */
function SetPinButton({ g, orderId, inline }: { g: S["GalleryOut"]; orderId: string; inline: boolean }) {
  const [open, setOpen] = useState(false);
  if (inline)
    return (
      <Button
        onClick={() => {
          const pin = document.getElementById("g-pin");
          pin?.scrollIntoView({ behavior: "smooth", block: "center" });
          pin?.focus({ preventScroll: true });
        }}
      >
        Set a PIN
      </Button>
    );
  return (
    <>
      <Button onClick={() => setOpen(true)}>Set a PIN</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>How clients get in</DialogTitle>
            <DialogDescription>
              Links to the gallery ask for this before showing photos. Send it separately from the link.
            </DialogDescription>
          </DialogHeader>
          <AccessControl g={g} orderId={orderId} idPrefix="dialog" />
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>
              Done
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

/** The next step shared by both tabs before the links are live: a PIN, then sharing. */
function shareStep(
  g: S["GalleryOut"],
  orderId: string,
  save: ReturnType<typeof useSaveGallery>,
  inlinePin: boolean,
) {
  if (g.published) return null;
  if (g.access_mode === "pin" && !g.pin_set)
    return <SetPinButton g={g} orderId={orderId} inline={inlinePin} />;
  return <Button onClick={() => save({ published: true }, "Gallery shared")}>Share the gallery</Button>;
}

function wa(phone: string | null | undefined, text: string) {
  return `https://wa.me/${(phone ?? "").replace(/\D/g, "")}?text=${encodeURIComponent(text)}`;
}

const selectionMessage = (g: S["GalleryOut"], link: string) =>
  `Your photos from ${g.title} are ready to choose: ${link}${g.access_mode === "pin" ? " (we'll share the PIN separately)" : ""}`;

/* ------------------------------------------------------------------------------------------------ */
/* Album selection                                                                                  */
/* ------------------------------------------------------------------------------------------------ */

/**
 * The booking's Album selection tab: the couple and family choose photos for the album.
 * 1. Status: where the selection stands and the one next step (PIN, share, send to the couple)
 * 2. Links: one card per person choosing, each with its own link, plus "Add a family member"
 * 3. Picks: progress, everyone's marks merged, the Drive copy and reports
 * 4. Settings: how they get in and the pick rules up front; buttons, look and downloads folded
 */
export function AlbumSelectionTab({ orderId, clientPhone, secondPhone }: Props) {
  const { allowed, gallery } = useTabGallery(orderId);
  const picks = usePicks(orderId);
  const save = useSaveGallery(orderId);
  const can = useCan();
  const cull = useCullHandoff(orderId);
  if (!allowed) return null;
  if (gallery.isPending) return <RowsSkeleton rows={4} />;
  if (gallery.isError) return <ErrorState error={gallery.error} onRetry={() => gallery.refetch()} />;
  const g = gallery.data;
  const submitted = g.selectors.filter((x) => x.submitted_at).length;
  const couple = g.selectors.find((s) => s.is_primary);

  // Culled photos waiting to be added come first; their card holds the primary button until then.
  const culling = cullPending(cull.data);
  let next = culling ? null : shareStep(g, orderId, save, true);
  if (!culling && !next && couple && !couple.submitted_at)
    next = (
      <a
        className={buttonVariants()}
        target="_blank"
        rel="noopener noreferrer"
        href={wa(couple.phone ?? clientPhone, selectionMessage(g, couple.link))}
      >
        <WhatsAppIcon className="size-4" aria-hidden /> Send to the couple
      </a>
    );

  const status =
    g.selectors.length === 0
      ? `${g.photo_count} photos. Nobody is choosing yet.`
      : `${g.photo_count} photos · ${submitted} of ${g.selectors.length} submitted` +
        (g.selection_deadline ? ` · closes ${formatDate(g.selection_deadline)}` : "") +
        (g.pick_limit ? ` · up to ${g.pick_limit} each` : "") +
        (g.selection_enabled ? "" : " · selection is closed");

  return (
    <div className="space-y-section">
      <StatusCard
        tone="brand"
        icon={Heart}
        title="Album selection"
        status={status}
        g={g}
        orderId={orderId}
        next={next}
      />

      {can("media.manage") ? <CullHandoff orderId={orderId} /> : null}

      <Section
        look="band"
        icon={Link2}
        id="selection-links"
        title="Album selection links"
        description="Each person choosing gets their own link, so their picks stay separate."
      >
        <Selectors g={g} orderId={orderId} clientPhone={clientPhone} secondPhone={secondPhone} />
      </Section>

      <Section
        look="ruled"
        icon={Star}
        id="picks"
        title="Picks and download"
        description="Everyone's marks in one place, then copied to Drive for the album designer."
      >
        <SelectionProgress g={g} picks={picks.data} />
        <MergedPicks
          orderId={orderId}
          picks={picks}
          driveUrls={g.drive_export_urls}
          deleteOn={g.drive_export_delete_on}
          sizeGb={g.drive_export_gb}
          canExport={can("media.manage")}
        />
        <Downloads orderId={orderId} />
      </Section>

      <SettingsArea
        id="selection-settings"
        title="Album selection settings"
        description="Changes save as you make them."
        essentials={
          <>
            <AccessControl g={g} orderId={orderId} />
            <PickRules g={g} orderId={orderId} />
          </>
        }
        more={[
          {
            value: "buttons",
            title: "Buttons and reminders",
            summary: summaries.buttons(g),
            children: <SelectionButtons g={g} orderId={orderId} />,
          },
          {
            value: "look",
            title: "Gallery look",
            summary: summaries.look(g),
            children: <LookControl g={g} orderId={orderId} />,
          },
          {
            value: "downloads",
            title: "Downloads for the couple and family",
            summary: summaries.familyDownloads(g),
            children: <FamilyDownloadsControl g={g} orderId={orderId} />,
          },
        ]}
      />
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
  secondPhone?: string | null;
}) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [adding, setAdding] = useState(false);
  const [sharing, setSharing] = useState<S["SelectorOut"] | null>(null);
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
      showError(e, "Couldn't update.");
    }
  }

  const ordered = [...g.selectors].sort((a, b) => Number(b.is_primary) - Number(a.is_primary));

  return (
    <>
      <ul className="grid gap-4 md:grid-cols-2">
        {ordered.map((s) => {
          const who = s.is_primary ? "The couple" : s.name;
          return (
            <LinkCard
              key={s.id}
              tone="brand"
              icon={s.is_primary ? Heart : Users}
              title={s.is_primary ? `${s.name} (couple)` : s.name}
              badge={
                s.submitted_at ? (
                  <Badge variant="success">Submitted</Badge>
                ) : s.last_seen_at ? (
                  <Badge variant="info">Choosing</Badge>
                ) : (
                  <Badge variant="neutral">Not opened</Badge>
                )
              }
              description={
                <>
                  <span className="tabular-nums">
                    {s.selected} selected, {s.important} important, {s.removed} removed
                  </span>
                  {s.submitted_at
                    ? `. Submitted ${formatDate(s.submitted_at)}`
                    : s.last_seen_at
                      ? `. Last seen ${formatDate(s.last_seen_at)}`
                      : null}
                </>
              }
              link={s.link}
              copyLabel={`Copy ${who === "The couple" ? "the couple's" : `${s.name}'s`} album selection link`}
              details={accessLine(g)}
              actions={
                <>
                  <Button
                    variant="outline"
                    size="sm"
                    className="min-h-10"
                    onClick={() => setSharing(s)}
                    aria-label={`Send ${s.name}'s album selection link on WhatsApp`}
                  >
                    <WhatsAppIcon className="size-4" aria-hidden /> WhatsApp
                  </Button>
                  {s.is_primary && secondPhone ? (
                    <a
                      className={buttonVariants({ variant: "ghost", size: "sm", className: "min-h-10" })}
                      target="_blank"
                      rel="noopener noreferrer"
                      href={wa(secondPhone, selectionMessage(g, s.link))}
                    >
                      <WhatsAppIcon className="size-4" aria-hidden /> Second number
                    </a>
                  ) : null}
                </>
              }
              menu={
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
              }
            />
          );
        })}
        <li>
          <button
            type="button"
            onClick={() => setAdding(true)}
            className="border-line-strong text-ink-soft hover:bg-champagne-subtle hover:text-ink flex h-full min-h-40 w-full flex-col items-center justify-center gap-2 rounded-2xl border border-dashed p-5 text-sm font-medium transition-colors"
          >
            <span className={cn("flex size-11 items-center justify-center rounded-xl", TONE_TILE.brand)}>
              <UserPlus className="size-5" aria-hidden />
            </span>
            Add a family member
            <span className="text-ink-muted text-caption font-normal">
              They get their own link, so their picks stay separate.
            </span>
          </button>
        </li>
      </ul>
      <ShareLinkDialog
        gallery={g}
        kind={sharing ? "selection" : null}
        link={sharing?.link ?? ""}
        phone={sharing ? (sharing.phone ?? (sharing.is_primary ? clientPhone : null)) : null}
        recipientName={sharing?.name}
        onOpenChange={(open) => !open && setSharing(null)}
      />
      <Dialog open={adding} onOpenChange={setAdding}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add a family member</DialogTitle>
            <DialogDescription>
              They get their own album selection link, so their picks stay separate.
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
    </>
  );
}

/* ------------------------------------------------------------------------------------------------ */
/* Spotlight                                                                                          */
/* ------------------------------------------------------------------------------------------------ */

/**
 * The booking's Spotlight tab: guests take a selfie and see the photos they appear in, and family
 * and friends can view the gallery.
 * 1. Status: whether Spotlight is on, its numbers, and the one next step (turn on, PIN, share)
 * 2. Links: the Spotlight link (event code, QR poster) and the view-only gallery link
 * 3. How it's going: usage and the people found
 * 4. Settings: who sees what and guest downloads up front; studio QR, guest form, protection folded
 */
export function FindMeTab({ orderId, bookingUrl }: Props) {
  const { allowed, gallery } = useTabGallery(orderId);
  const save = useSaveGallery(orderId);
  const qc = useQueryClient();
  const [sharing, setSharing] = useState<ShareKind | null>(null);
  if (!allowed) return null;
  if (gallery.isPending) return <RowsSkeleton rows={4} />;
  if (gallery.isError) return <ErrorState error={gallery.error} onRetry={() => gallery.refetch()} />;
  const g = gallery.data;
  const search = g.guest_search;

  const next = !g.ai_enabled ? (
    <Button onClick={() => save({ ai_enabled: true }, `${FIND_ME} is on`)}>Turn on {FIND_ME}</Button>
  ) : (
    shareStep(g, orderId, save, false)
  );
  const status = !g.ai_enabled
    ? "Off. Guests take a selfie and see only the photos they appear in. Uses one AI event from your plan."
    : search
      ? `${search.photos_indexed} photos scanned · ${search.guests_searched} guests searched · ${search.guests_matched} found their photos`
      : "On. Numbers appear once guests start searching.";

  return (
    <div className="space-y-section">
      <StatusCard
        tone="peacock"
        icon={ScanFace}
        title={FIND_ME}
        status={status}
        g={g}
        orderId={orderId}
        next={next}
      />

      <Section
        look="band"
        icon={Link2}
        id="find-me-links"
        title="Links for guests"
        description={`${FIND_ME} for everyone at the wedding; the viewing link for close family and friends.`}
      >
        <ul className="grid gap-4 md:grid-cols-2">
          <LinkCard
            tone="peacock"
            icon={ScanFace}
            title={`${FIND_ME} link`}
            badge={g.ai_enabled ? null : <Badge variant="neutral">Off</Badge>}
            description="Guests take a selfie and see the photos they appear in. The selfie is deleted right after."
            link={g.guest_link}
            copyLabel={`Copy the ${FIND_ME} link`}
            details={
              <>
                Event code <strong className="text-ink tracking-wider tabular-nums">{g.guest_code}</strong>
                <span className="text-ink-muted text-caption block">
                  Guests without a camera app type this on the {FIND_ME} page. It isn&apos;t a PIN.
                </span>
              </>
            }
            actions={
              <>
                <Button
                  variant="outline"
                  size="sm"
                  className="min-h-10"
                  onClick={() => setSharing("guests")}
                  aria-label={`Message with the ${FIND_ME} link`}
                >
                  <WhatsAppIcon className="size-4" aria-hidden /> Message
                </Button>
                <Link
                  href={`${bookingUrl}/poster`}
                  className={buttonVariants({ variant: "ghost", size: "sm", className: "min-h-10" })}
                >
                  <QrCode className="size-4" aria-hidden /> QR poster
                </Link>
              </>
            }
          />
          <LinkCard
            tone="gold"
            icon={Eye}
            title="View-only gallery"
            description="Family and friends see every photo; they can't choose for the album."
            link={g.view_link}
            copyLabel="Copy the view-only gallery link"
            details={accessLine(g)}
            actions={
              <Button
                variant="outline"
                size="sm"
                className="min-h-10"
                onClick={() => setSharing("view")}
                aria-label="Message with the view-only gallery link"
              >
                <WhatsAppIcon className="size-4" aria-hidden /> Message
              </Button>
            }
          />
        </ul>
        <ShareLinkDialog
          gallery={g}
          kind={sharing}
          link={sharing === "view" ? g.view_link : g.guest_link}
          onOpenChange={(open) => !open && setSharing(null)}
        />
      </Section>

      <Section
        look="ruled"
        tone="peacock"
        icon={ChartColumn}
        id="find-me-usage"
        title="How it's going"
        description="Gallery opens, downloads and guests who found their photos."
        actions={
          search ? (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => qc.invalidateQueries({ queryKey: galleryKeys.gallery(orderId) })}
            >
              <RefreshCw className="size-4" aria-hidden /> Refresh
            </Button>
          ) : null
        }
      >
        <Insights orderId={orderId} />
      </Section>

      <Section
        look="ruled"
        tone="peacock"
        icon={Users}
        id="g-people"
        title="People"
        description="Faces grouped across this event's photos."
      >
        <People orderId={orderId} enabled={g.ai_enabled} />
      </Section>

      <SettingsArea
        id="find-me-settings"
        title={`${FIND_ME} settings`}
        description="Changes save as you make them."
        essentials={
          <>
            {g.ai_enabled ? null : <FindMeSwitch g={g} orderId={orderId} />}
            <VisibilityControl g={g} orderId={orderId} />
            <GuestDownloadsControl g={g} orderId={orderId} />
          </>
        }
        more={[
          {
            value: "page",
            title: `Studio QR and ${FIND_ME} page`,
            summary: summaries.findMePage(g),
            children: <FindMePageControl g={g} orderId={orderId} />,
          },
          {
            value: "growth",
            title: "Guest details and follow card",
            summary: summaries.growth(g),
            children: <GrowthControl g={g} orderId={orderId} />,
          },
          {
            value: "protection",
            title: "Watermark and screenshots",
            summary: summaries.protection(g),
            children: <ProtectionControl g={g} orderId={orderId} />,
          },
        ]}
      />
    </div>
  );
}

/* ------------------------------------------------------------------------------------------------ */
/* Shared pieces                                                                                    */
/* ------------------------------------------------------------------------------------------------ */

function People({ orderId, enabled }: { orderId: string; enabled: boolean }) {
  const qc = useQueryClient();
  const people = usePeople(orderId, enabled);
  const [busy, setBusy] = useState(false);
  if (!enabled)
    return (
      <EmptyState
        tone="peacock"
        title={`${FIND_ME} is off`}
        body={`Turn on ${FIND_ME} above to group this event's photos by person.`}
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
