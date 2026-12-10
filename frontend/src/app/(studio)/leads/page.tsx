"use client";

import { Inbox } from "lucide-react";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { RecordList, ViewToggle, type RecordView } from "@/components/shared/record-view";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { FilterChips } from "@/components/shared/filter-chips";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan } from "@/features/auth/me-context";
import { useConvertLead, useLeads, useUpdateLead } from "@/features/crm/api";
import { NewEnquiry } from "@/features/crm/new-enquiry";
import { FollowUpDialog } from "@/features/crm/follow-up-dialog";
import {
  LeadCard,
  LeadFilterBar,
  NO_FILTERS,
  StudioPageLink,
  matchesFilters,
  matchesStatus,
  type Lead,
  type LeadFilters,
  type LeadStatus,
  type StatusFilter,
} from "@/features/crm/leads";
import { VIA_LABEL, useEnquiryFunnel, type Via } from "@/features/profile/api";
import { ApiError } from "@/lib/api/errors";

/** Which channel links bring enquiries, and how many become clients and bookings (last 90 days). */
function Funnel() {
  const funnel = useEnquiryFunnel();
  const rows = funnel.data?.rows ?? [];
  if (!rows.length) return null;
  return (
    <Panel flush>
      <div className="border-line border-b px-5 py-4">
        <h2 className="text-subsection text-ink font-sans font-semibold">Where enquiries come from</h2>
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
const STATUS_CHIPS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "open", label: "Open" },
  { value: "new", label: "New" },
  { value: "contacted", label: "Contacted" },
  { value: "converted", label: "Clients" },
  { value: "closed", label: "Lost" },
];

export default function LeadsPage() {
  const can = useCan();
  const [view, setView] = useState<RecordView>("cards");
  const [status, setStatusFilter] = useState<StatusFilter>("all");
  const [filters, setFilters] = useState<LeadFilters>(NO_FILTERS);
  const writable = can("clients.write");
  const leads = useLeads();
  const update = useUpdateLead();
  const convert = useConvertLead();
  const router = useRouter();
  const canBook = can("bookings.write");
  const [followUp, setFollowUp] = useState<Lead | null>(null);

  const all = useMemo(() => leads.data ?? [], [leads.data]);
  // Status counts follow the other filters, so each chip says how many it would show.
  const filtered = useMemo(() => all.filter((l) => matchesFilters(l, filters)), [all, filters]);
  const shown = filtered.filter((l) => matchesStatus(l, status));
  const sources = useMemo(() => [...new Set(all.map((l) => l.source))].sort(), [all]);
  const openCount = all.filter((l) => matchesStatus(l, "open")).length;
  const overdue = all.filter(
    (l) => matchesStatus(l, "open") && l.next_follow_up && new Date(l.next_follow_up) < new Date(),
  ).length;

  async function setStatus(lead: Lead, next: LeadStatus) {
    try {
      await update.mutateAsync({ id: lead.id, status: next });
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't update the lead.");
    }
  }
  /** Lost is one click with an Undo in the toast (no reason is stored for lost leads yet). */
  async function markLost(lead: Lead) {
    const before = lead.status as LeadStatus;
    try {
      await update.mutateAsync({ id: lead.id, status: "closed" });
      toast.success(`${lead.name} marked as lost`, {
        duration: 10_000,
        action: { label: "Undo", onClick: () => void setStatus(lead, before) },
      });
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't update the lead.");
    }
  }
  /** Makes the client (if needed) and opens a new Query booking for them. */
  async function toBooking(lead: Lead) {
    try {
      const done = lead.client_id ? lead : await convert.mutateAsync(lead.id);
      router.push(`/bookings/new?client=${done.client_id}&stage=query&lead=${lead.id}`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't add the client.");
    }
  }
  async function makeClient(lead: Lead) {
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
        meta={
          leads.data ? (
            <>
              <span>
                <strong className="text-ink font-semibold tabular-nums">{openCount}</strong> open{" "}
                {openCount === 1 ? "enquiry" : "enquiries"}
              </span>
              {overdue ? (
                <span className="text-danger font-medium">
                  {overdue} overdue {overdue === 1 ? "follow-up" : "follow-ups"}
                </span>
              ) : null}
            </>
          ) : null
        }
        actions={
          <>
            <ViewToggle label="Leads view" view={view} onChange={setView} />
            <StudioPageLink />
            {writable ? (
              <NewEnquiry
                onSaved={() => {
                  setStatusFilter("all");
                  setFilters(NO_FILTERS);
                }}
              />
            ) : null}
          </>
        }
      />
      {leads.isPending ? <RowsSkeleton /> : null}
      {leads.isError ? <ErrorState error={leads.error} onRetry={() => leads.refetch()} /> : null}
      {leads.data?.length === 0 ? (
        <EmptyState
          tone="info"
          icon={Inbox}
          title="No leads yet"
          body="Share your studio page, or wait for the Enquire button in galleries and guest pages. New enquiries also show in the bell."
        />
      ) : null}
      {all.length ? (
        <section aria-label="Lead list" className="space-y-4">
          <FilterChips
            label="Lead status"
            value={status}
            onChange={setStatusFilter}
            chips={STATUS_CHIPS.map((c) => ({
              ...c,
              count: filtered.filter((l) => matchesStatus(l, c.value)).length,
            }))}
          />
          <LeadFilterBar value={filters} onChange={setFilters} sources={sources} />
          {shown.length ? (
            <RecordList label="Leads" view={view} wide>
              {shown.map((l) => (
                <li key={l.id} className="min-w-0">
                  <LeadCard
                    lead={l}
                    writable={writable}
                    canBook={canBook}
                    busy={convert.isPending}
                    onStatus={(next) => setStatus(l, next)}
                    onFollowUp={() => setFollowUp(l)}
                    onBook={() => toBooking(l)}
                    onMakeClient={() => makeClient(l)}
                    onMarkLost={() => markLost(l)}
                  />
                </li>
              ))}
            </RecordList>
          ) : (
            <EmptyState
              tone="info"
              title="No leads match"
              body="Try another status or clear the filters to see every enquiry."
            />
          )}
        </section>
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
