"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan } from "@/features/auth/me-context";
import { displayPhone } from "@/features/clients/people";
import { useConvertLead, useLeads, useUpdateLead } from "@/features/crm/api";
import { NewEnquiry } from "@/features/crm/new-enquiry";
import { FollowUpDialog } from "@/features/crm/follow-up-dialog";
import { VIA_LABEL, useEnquiryFunnel, type Via } from "@/features/profile/api";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { formatDate, formatDateTime, whatsappLink } from "@/lib/format";

type Status = S["LeadUpdate"]["status"];
const SOURCE: Record<string, string> = {
  gallery: "Gallery",
  portfolio: "Portfolio page",
  guest: "Guest selfie page",
  profile: "Studio page",
  manual: "Added by studio",
};

/** Which channel links bring enquiries, and how many become clients and bookings (last 90 days). */
function Funnel() {
  const funnel = useEnquiryFunnel();
  const rows = funnel.data?.rows ?? [];
  if (!rows.length) return null;
  return (
    <Panel flush>
      <div className="border-line border-b px-5 py-4">
        <h2 className="text-subsection text-ink font-semibold">Where enquiries come from</h2>
        <p className="text-ink-soft text-caption">Your studio page, last 90 days, by the link people used</p>
      </div>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Link</TableHead>
            <TableHead className="text-right">Opened</TableHead>
            <TableHead className="hidden text-right sm:table-cell">Started form</TableHead>
            <TableHead className="text-right">Enquiries</TableHead>
            <TableHead className="hidden text-right sm:table-cell">Quoted</TableHead>
            <TableHead className="text-right">Booked</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={r.via}>
              <TableCell className="text-ink font-medium">{VIA_LABEL[r.via as Via] ?? r.via}</TableCell>
              <TableCell className="text-right tabular-nums">{r.opens}</TableCell>
              <TableCell className="hidden text-right tabular-nums sm:table-cell">{r.starts}</TableCell>
              <TableCell className="text-right tabular-nums">{r.enquiries}</TableCell>
              <TableCell className="hidden text-right tabular-nums sm:table-cell">{r.quoted}</TableCell>
              <TableCell className="text-right tabular-nums">{r.booked}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Panel>
  );
}
const STATUS: Record<string, { label: string; variant: "info" | "warning" | "success" | "neutral" }> = {
  new: { label: "New", variant: "info" },
  contacted: { label: "Contacted", variant: "warning" },
  converted: { label: "Client", variant: "success" },
  closed: { label: "Closed", variant: "neutral" },
};

export default function LeadsPage() {
  const can = useCan();
  const writable = can("clients.write");
  const leads = useLeads();
  const update = useUpdateLead();
  const convert = useConvertLead();
  const router = useRouter();
  const canBook = can("bookings.write");
  const [followUp, setFollowUp] = useState<S["LeadOut"] | null>(null);

  const [search, setSearch] = useState("");
  const [view, setView] = useState("active");
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 60_000);
    return () => window.clearInterval(timer);
  }, []);
  const all = leads.data ?? [];
  const isActive = (l: S["LeadOut"]) => l.status === "new" || l.status === "contacted";
  const isDue = (l: S["LeadOut"]) =>
    isActive(l) && !!l.next_follow_up && Date.parse(l.next_follow_up) <= now;
  const term = search.trim().toLowerCase();
  const visible = all.filter((l) => {
    const matchesView = view === "all" || (view === "active" && isActive(l)) ||
      (view === "due" && isDue(l)) || l.status === view;
    return matchesView && [l.name, l.phone, l.email, l.message, l.service, l.source, l.source_ref]
      .some((v) => v?.toLowerCase().includes(term));
  }).sort((a, b) => Number(isDue(b)) - Number(isDue(a)) ||
    (isDue(a) && isDue(b) ? Date.parse(a.next_follow_up!) - Date.parse(b.next_follow_up!) : 0) ||
    Date.parse(b.created_at) - Date.parse(a.created_at));

  async function setStatus(lead: S["LeadOut"], status: Status) {
    try {
      await update.mutateAsync({ id: lead.id, status });
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't update the lead.");
    }
  }
  /** Makes the client (if needed) and opens a new Query booking for them. */
  async function toBooking(lead: S["LeadOut"]) {
    try {
      const done = lead.client_id ? lead : await convert.mutateAsync(lead.id);
      router.push(`/bookings/new?client=${done.client_id}&stage=query&lead=${lead.id}`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't add the client.");
    }
  }
  async function makeClient(lead: S["LeadOut"]) {
    try {
      await convert.mutateAsync(lead.id);
      toast.success(`${lead.name} added to clients`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't add the client.");
    }
  }

  return (
    <PageContainer>
      <PageHeader
        title="Leads"
        description="People who enquired on your studio page, in a gallery or on the guest page. Turn one into a booking: their date and message carry over, and the quotation opens once you save."
        actions={
          <div className="flex flex-wrap gap-2">
            {writable ? <NewEnquiry onSaved={() => { setView("active"); setSearch(""); }} /> : null}
            <Link href="/settings/page" className={buttonVariants({ variant: "outline" })}>
              Studio page and links
            </Link>
          </div>
        }
      />
      {all.length > 0 ? (
        <div className="flex flex-wrap items-center gap-3">
          <Input aria-label="Search enquiries" placeholder="Search name, contact or enquiry" value={search}
            onChange={(e) => setSearch(e.target.value)} className="max-w-sm" />
          <NativeSelect aria-label="Filter enquiries" value={view} onChange={(e) => setView(e.target.value)}>
            <option value="active">Open ({all.filter(isActive).length})</option>
            <option value="due">Follow-up due ({all.filter(isDue).length})</option>
            <option value="new">New</option>
            <option value="contacted">Contacted</option>
            <option value="converted">Converted to client</option>
            <option value="closed">Closed</option>
            <option value="all">All enquiries</option>
          </NativeSelect>
          <p className="text-ink-muted text-caption" aria-live="polite">{visible.length} of {all.length} enquiries</p>
        </div>
      ) : null}
      {leads.isPending ? <RowsSkeleton /> : null}
      {leads.isError ? <ErrorState error={leads.error} onRetry={() => leads.refetch()} /> : null}
      {leads.data?.length === 0 ? (
        <EmptyState
          title="No leads yet"
          body="Share your studio page, or wait for the Enquire button in galleries and guest pages. New enquiries also show in the bell."
        />
      ) : null}
      {all.length > 0 && visible.length === 0 ? (
        <EmptyState title="No matching enquiries" body="Clear the search or choose another status." />
      ) : null}
      {visible.length > 0 ? (
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Contact</TableHead>
                <TableHead>Message</TableHead>
                <TableHead>From</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="w-0">
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {visible.map((l) => {
                const status = STATUS[l.status] ?? { label: l.status, variant: "neutral" as const };
                return (
                  <TableRow key={l.id} className="align-top">
                    <TableCell className="align-top">
                      <p className="text-ink font-medium">{l.name}</p>
                      <p className="text-ink-muted text-caption">Received {formatDateTime(l.created_at)}</p>
                      {l.next_follow_up ? (
                        <p
                          className={
                            new Date(l.next_follow_up) < new Date()
                              ? "text-danger text-caption"
                              : "text-champagne-deep text-caption"
                          }
                        >
                          Follow up {formatDateTime(l.next_follow_up)}
                        </p>
                      ) : null}
                    </TableCell>
                    <TableCell className="align-top text-sm">
                      {l.phone ? (
                        <a
                          className="text-ink block tabular-nums hover:underline"
                          href={whatsappLink(l.phone, `Hi ${l.name}, thanks for your enquiry.`)}
                          target="_blank"
                          rel="noopener"
                        >
                          {displayPhone(l.phone)}
                        </a>
                      ) : null}
                      {l.email ? (
                        <a className="text-ink-soft block hover:underline" href={`mailto:${l.email}`}>
                          {l.email}
                        </a>
                      ) : null}
                      {!l.phone && !l.email ? <span className="text-ink-muted">—</span> : null}
                    </TableCell>
                    <TableCell className="max-w-xs align-top text-sm whitespace-normal">
                      {l.service ? <p className="text-ink-soft">Asked about {l.service}</p> : null}
                      {l.slot ? <p className="text-ink-soft">Time: {l.slot}</p> : null}
                      {l.event_date ? (
                        <p className="text-ink-soft">
                          Event{" "}
                          <span className="text-ink text-base tabular-nums">{formatDate(l.event_date)}</span>
                        </p>
                      ) : null}
                      {l.message ? (
                        <p className="text-ink line-clamp-3 whitespace-pre-line">{l.message}</p>
                      ) : (
                        <p className="text-ink-muted">—</p>
                      )}
                    </TableCell>
                    <TableCell className="text-ink-soft align-top text-sm">
                      {SOURCE[l.source] ?? l.source}
                      {l.source_ref ? (
                        <span className="text-ink-muted text-caption block">
                          {VIA_LABEL[l.source_ref as Via] ?? l.source_ref}
                        </span>
                      ) : null}
                    </TableCell>
                    <TableCell className="align-top">
                      {writable && l.status !== "converted" ? (
                        <NativeSelect
                          aria-label={`Status for ${l.name}`}
                          className="w-36"
                          value={l.status}
                          onChange={(e) => setStatus(l, e.target.value as Status)}
                        >
                          <option value="new">New</option>
                          <option value="contacted">Contacted</option>
                          <option value="closed">Closed</option>
                        </NativeSelect>
                      ) : (
                        <Badge variant={status.variant}>{status.label}</Badge>
                      )}
                    </TableCell>
                    <TableCell className="text-right align-top">
                      <div className="flex flex-wrap justify-end gap-1.5">
                        {writable && l.status !== "closed" ? (
                          <Button size="sm" variant="ghost" onClick={() => setFollowUp(l)}>
                            Follow up
                          </Button>
                        ) : null}
                        {writable && canBook ? (
                          <Button size="sm" disabled={convert.isPending} onClick={() => toBooking(l)}>
                            Turn into booking
                          </Button>
                        ) : null}
                        {l.client_id ? (
                          <Link
                            className={buttonVariants({ variant: "ghost", size: "sm" })}
                            href={`/clients/${l.client_id}`}
                          >
                            Open client
                          </Link>
                        ) : writable ? (
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={convert.isPending}
                            onClick={() => makeClient(l)}
                          >
                            Add as client
                          </Button>
                        ) : null}
                      </div>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </Panel>
      ) : null}
      <Funnel />
      {followUp ? (
        <FollowUpDialog
          key={followUp.id}
          lead={followUp}
          open
          onOpenChange={(o) => !o && setFollowUp(null)}
        />
      ) : null}
    </PageContainer>
  );
}
