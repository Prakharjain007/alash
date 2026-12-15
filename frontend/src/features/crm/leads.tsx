"use client";

import { Ban, CalendarPlus, Clock, Globe, RotateCcw, Search, UserPlus, UserRound } from "lucide-react";
import Link from "next/link";

import { PhoneActions } from "@/components/shared/phone-actions";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { displayPhone } from "@/features/clients/people";
import { VIA_LABEL, type Via } from "@/features/profile/api";
import type { S } from "@/features/studio-data";
import { formatDate, formatDateTime, toIsoDate, whatsappLink } from "@/lib/format";
import { cn } from "@/lib/utils";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

export type Lead = S["LeadOut"];
export type LeadStatus = S["LeadUpdate"]["status"];

export const SOURCE: Record<string, string> = {
  gallery: "Gallery",
  portfolio: "Portfolio page",
  guest: "Spotlight page",
  profile: "Studio website",
};

/** "closed" is shown to the studio as Lost: the enquiry didn't turn into work. */
export const STATUS: Record<string, { label: string; variant: "info" | "warning" | "success" | "neutral" }> =
  {
    new: { label: "New", variant: "info" },
    contacted: { label: "Contacted", variant: "warning" },
    converted: { label: "Client", variant: "success" },
    closed: { label: "Lost", variant: "neutral" },
  };

// --- Filters (client side: the API returns the studio's latest 500 leads) -----------------------

export type StatusFilter = "open" | "new" | "contacted" | "converted" | "closed" | "all";
export type Received = "any" | "7" | "30" | "90";
export type EventWhen = "any" | "upcoming" | "30" | "90" | "past" | "none";
export type LeadFilters = { q: string; received: Received; event: EventWhen; source: string };
export const NO_FILTERS: LeadFilters = { q: "", received: "any", event: "any", source: "all" };

/** The lead's event date as YYYY-MM-DD, or null when it's missing or free text. */
function eventIso(lead: Lead): string | null {
  const m = lead.event_date?.match(/^\d{4}-\d{2}-\d{2}/);
  return m ? m[0] : null;
}

function daysFromToday(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return toIsoDate(d);
}

export function matchesStatus(lead: Lead, status: StatusFilter): boolean {
  if (status === "all") return true;
  if (status === "open") return lead.status === "new" || lead.status === "contacted";
  return lead.status === status;
}

export function matchesFilters(lead: Lead, f: LeadFilters): boolean {
  const q = f.q.trim().toLowerCase();
  if (q) {
    const digits = q.replace(/\D/g, "");
    const text = [lead.name, lead.email, lead.service, lead.message, lead.slot]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    const phoneHit = digits.length >= 3 && (lead.phone ?? "").replace(/\D/g, "").includes(digits);
    if (!text.includes(q) && !phoneHit) return false;
  }
  if (f.received !== "any") {
    const since = Date.now() - Number(f.received) * 86_400_000;
    if (new Date(lead.created_at).getTime() < since) return false;
  }
  if (f.event !== "any") {
    const date = eventIso(lead);
    const today = toIsoDate(new Date());
    if (f.event === "none") {
      if (date) return false;
    } else if (!date) {
      return false;
    } else if (f.event === "past") {
      if (date >= today) return false;
    } else {
      if (date < today) return false;
      if (f.event !== "upcoming" && date > daysFromToday(Number(f.event))) return false;
    }
  }
  if (f.source !== "all" && lead.source !== f.source) return false;
  return true;
}

export function LeadFilterBar({
  value,
  onChange,
  sources,
}: {
  value: LeadFilters;
  onChange: (next: LeadFilters) => void;
  sources: string[];
}) {
  const dirty = value.q !== "" || value.received !== "any" || value.event !== "any" || value.source !== "all";
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[minmax(0,1.6fr)_repeat(3,minmax(0,1fr))_auto] lg:items-end">
      <div className="relative sm:col-span-2 lg:col-span-1">
        <Search
          aria-hidden
          className="text-ink-muted pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2"
        />
        <Input
          type="search"
          aria-label="Search leads"
          placeholder="Name, phone, service or message"
          className="pl-9"
          value={value.q}
          onChange={(e) => onChange({ ...value, q: e.target.value })}
        />
      </div>
      <NativeSelect
        aria-label="Received"
        value={value.received}
        onChange={(e) => onChange({ ...value, received: e.target.value as Received })}
      >
        <option value="any">Received: any time</option>
        <option value="7">Received: last 7 days</option>
        <option value="30">Received: last 30 days</option>
        <option value="90">Received: last 90 days</option>
      </NativeSelect>
      <NativeSelect
        aria-label="Event date"
        value={value.event}
        onChange={(e) => onChange({ ...value, event: e.target.value as EventWhen })}
      >
        <option value="any">Event: any date</option>
        <option value="upcoming">Event: upcoming</option>
        <option value="30">Event: next 30 days</option>
        <option value="90">Event: next 90 days</option>
        <option value="past">Event: already past</option>
        <option value="none">Event: no date given</option>
      </NativeSelect>
      <NativeSelect
        aria-label="Source"
        value={value.source}
        onChange={(e) => onChange({ ...value, source: e.target.value })}
      >
        <option value="all">All sources</option>
        {sources.map((s) => (
          <option key={s} value={s}>
            {SOURCE[s] ?? s}
          </option>
        ))}
      </NativeSelect>
      {dirty ? (
        <Button variant="ghost" onClick={() => onChange(NO_FILTERS)}>
          Clear filters
        </Button>
      ) : null}
    </div>
  );
}

// --- One lead ---------------------------------------------------------------------------------

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0 wrap-anywhere">
      <dt className="text-ink-muted text-caption">{label}</dt>
      <dd className="text-ink text-sm font-semibold">{children}</dd>
    </div>
  );
}

export function LeadCard({
  lead: l,
  writable,
  canBook,
  busy,
  onStatus,
  onFollowUp,
  onBook,
  onMakeClient,
  onMarkLost,
}: {
  lead: Lead;
  writable: boolean;
  canBook: boolean;
  busy: boolean;
  onStatus: (status: LeadStatus) => void;
  onFollowUp: () => void;
  onBook: () => void;
  onMakeClient: () => void;
  onMarkLost: () => void;
}) {
  const status = STATUS[l.status] ?? { label: l.status, variant: "neutral" as const };
  const overdue = l.next_follow_up && new Date(l.next_follow_up) < new Date();
  const lost = l.status === "closed";
  const open = l.status === "new" || l.status === "contacted";
  const eventText = [l.event_date ? formatDate(l.event_date) : null, l.slot].filter(Boolean).join(", ");
  const greeting = `Hi ${l.name}, thanks for your enquiry.`;
  const action = "gap-1.5";

  return (
    <>
      <div className="flex flex-wrap items-start gap-3">
        <span
          aria-hidden
          className="bg-rani-subtle text-rani-deep hidden size-10 shrink-0 items-center justify-center rounded-full text-base font-semibold sm:flex"
        >
          {l.name.trim().charAt(0).toUpperCase() || "?"}
        </span>
        <div className="min-w-[12rem] flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h2 className="text-ink font-sans text-base font-semibold wrap-anywhere">{l.name}</h2>
            <Badge variant={status.variant}>{status.label}</Badge>
          </div>
          <p className="text-ink-muted text-caption mt-0.5">Received {formatDateTime(l.created_at)}</p>
          {l.phone || l.email ? (
            <div className="text-ink-soft mt-1 flex flex-wrap items-center gap-x-3 text-sm">
              {l.phone ? (
                <PhoneActions
                  phone={l.phone}
                  display={displayPhone(l.phone)}
                  name={l.name}
                  message={greeting}
                />
              ) : null}
              {l.email ? (
                <a className="max-w-full wrap-anywhere hover:underline" href={`mailto:${l.email}`}>
                  {l.email}
                </a>
              ) : null}
            </div>
          ) : null}
        </div>
        {writable && open ? (
          <NativeSelect
            aria-label={`Status for ${l.name}`}
            className="w-34 shrink-0"
            value={l.status}
            onChange={(e) => onStatus(e.target.value as LeadStatus)}
          >
            <option value="new">New</option>
            <option value="contacted">Contacted</option>
          </NativeSelect>
        ) : null}
      </div>

      <dl className="bg-paper border-line mt-4 grid grid-cols-[repeat(auto-fit,minmax(7.5rem,1fr))] gap-x-5 gap-y-3 rounded-xl border px-4 py-3">
        <Fact label="Event date">
          {eventText || <span className="text-ink-muted font-normal">Not given</span>}
        </Fact>
        <Fact label="Asked about">
          {l.service || <span className="text-ink-muted font-normal">Not given</span>}
        </Fact>
        <Fact label="Source">
          {SOURCE[l.source] ?? l.source}
          {l.source_ref ? (
            <span className="text-ink-soft block font-normal">
              {VIA_LABEL[l.source_ref as Via] ?? l.source_ref}
            </span>
          ) : null}
        </Fact>
      </dl>

      {l.message ? (
        <blockquote className="border-champagne text-ink-soft mt-3 border-l-2 pl-3 text-sm wrap-anywhere whitespace-pre-line">
          {l.message}
        </blockquote>
      ) : null}

      {l.next_follow_up ? (
        <p
          className={cn(
            "mt-3 flex items-center gap-1.5 text-sm",
            overdue ? "text-danger font-medium" : "text-ink",
          )}
        >
          <Clock aria-hidden className="size-4 shrink-0" />
          {overdue ? "Overdue follow-up" : "Follow up"} {formatDateTime(l.next_follow_up)}
        </p>
      ) : null}

      <div className="border-line mt-4 flex flex-wrap items-center gap-2 border-t pt-3">
        {l.phone && !lost ? (
          <a
            href={whatsappLink(l.phone, greeting)}
            target="_blank"
            rel="noopener noreferrer"
            className={cn(buttonVariants({ variant: "outline", size: "sm" }), action, "[&_svg]:text-success")}
          >
            <WhatsAppIcon aria-hidden />
            Reply on WhatsApp
          </a>
        ) : null}
        {writable && canBook && !lost ? (
          <Button size="sm" variant="secondary" className={action} disabled={busy} onClick={onBook}>
            <CalendarPlus aria-hidden />
            Turn into booking
          </Button>
        ) : null}
        {writable && open ? (
          <Button size="sm" variant="ghost" className={action} onClick={onFollowUp}>
            <Clock aria-hidden />
            Follow up
          </Button>
        ) : null}
        {l.client_id ? (
          <Link
            className={cn(buttonVariants({ variant: "ghost", size: "sm" }), action)}
            href={`/clients/${l.client_id}`}
          >
            <UserRound aria-hidden />
            Open client
          </Link>
        ) : writable && !lost ? (
          <Button size="sm" variant="ghost" className={action} disabled={busy} onClick={onMakeClient}>
            <UserPlus aria-hidden />
            Add as client
          </Button>
        ) : null}
        {writable && open ? (
          <Button
            size="sm"
            variant="ghost"
            className={cn(action, "text-danger hover:bg-danger-subtle hover:text-danger ml-auto")}
            onClick={onMarkLost}
          >
            <Ban aria-hidden />
            Mark lost
          </Button>
        ) : null}
        {writable && lost ? (
          <Button
            size="sm"
            variant="outline"
            className={cn(action, "ml-auto")}
            onClick={() => onStatus("new")}
          >
            <RotateCcw aria-hidden />
            Reopen
          </Button>
        ) : null}
      </div>
    </>
  );
}

/** Link to the studio page settings, where the links that bring leads are made. */
export function StudioPageLink() {
  return (
    <Link href="/settings/page" className={cn(buttonVariants({ variant: "outline" }), "gap-1.5")}>
      <Globe aria-hidden />
      Studio website and links
    </Link>
  );
}
