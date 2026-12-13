"use client";

import { ArrowRight, Mail, MapPin, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { RecordList, ViewToggle, type RecordView } from "@/components/shared/record-view";
import { PhoneActions } from "@/components/shared/phone-actions";
import { RowActions } from "@/components/shared/row-actions";
import { Stat, StatGroup } from "@/components/shared/stat";
import { TONE_TILE } from "@/components/shared/tone";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatDisplayName } from "@/lib/format";
import { useCan } from "@/features/auth/me-context";
import { ClientDialog } from "@/features/clients/client-dialog";
import { ImportClientsDialog } from "@/features/clients/import-dialog";
import { displayPhone } from "@/features/clients/people";
import {
  useClientSummary,
  useClients,
  useDeleteClient,
  type ClientStage,
  type S,
} from "@/features/studio-data";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { showError } from "@/lib/notify";
import { cn } from "@/lib/utils";

/** Up to two initials for the client's avatar tile. */
function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "") + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase() || "?";
}

const PAGE = 25;

export default function ClientsPage() {
  const can = useCan();
  const [view, setView] = useState<RecordView>("cards");
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [dialog, setDialog] = useState<{ open: boolean; client?: S["ClientOut"] }>({ open: false });
  const [deleting, setDeleting] = useState<S["ClientOut"] | null>(null);
  const [stage, setStage] = useState<ClientStage | "all" | "past" | "lost">("all");
  // "past" and "lost" are client statuses (from their bookings, or marked by hand), the rest booking stages.
  const byStatus = stage === "past" || stage === "lost" ? stage : undefined;
  const query = useClients(
    q,
    offset,
    PAGE,
    stage === "all" || byStatus ? undefined : (stage as ClientStage),
    byStatus,
  );
  const remove = useDeleteClient();
  const summary = useClientSummary();
  const [importing, setImporting] = useState(false);
  const writable = can("clients.write");

  async function confirmDelete() {
    if (!deleting) return;
    const client = deleting;
    setDeleting(null);
    try {
      await remove.mutateAsync(client.id);
      toast.success(`${client.full_name} deleted`);
    } catch (e) {
      showError(e, "Couldn't delete the client.");
    }
  }

  return (
    <PageContainer>
      <PageHeader
        assistant={{ area: "clients" }}
        title="Clients"
        description="Families you shoot for, with their bookings, tasks and account book."
        actions={
          <>
            <a
              href="/api/v1/exports/clients.xlsx"
              download
              // Spreadsheets are desktop work: phones keep the header to Add client.
              className={cn(buttonVariants({ variant: "outline" }), "hidden sm:inline-flex")}
            >
              Export to Excel
            </a>
            {writable ? (
              <Button variant="outline" className="hidden sm:inline-flex" onClick={() => setImporting(true)}>
                Import from Excel
              </Button>
            ) : null}
            {writable ? <Button onClick={() => setDialog({ open: true })}>Add client</Button> : null}
          </>
        }
      />
      {summary.data && summary.data.total > 0 ? (
        <section aria-label="Client counts">
          <StatGroup>
            <Stat label="Clients" value={String(summary.data.total)} />
            <Stat label="Booked" value={String(summary.data.booked)} tone="success" />
            <Stat
              label="Queries"
              value={String(summary.data.queries)}
              tone={summary.data.queries > 0 ? "warning" : "default"}
              hint="Not booked yet"
            />
            <Stat
              label="No bookings"
              value={String(summary.data.no_bookings)}
              hint="Leads and past enquiries"
            />
          </StatGroup>
        </section>
      ) : null}
      <div className="space-y-4">
        <div
          role="group"
          aria-label="Client filters"
          className="border-line bg-surface shadow-card space-y-3 rounded-xl border p-3 sm:p-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="relative w-full max-w-md">
              <Search
                className="text-burgundy pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2"
                aria-hidden
              />
              <Input
                type="search"
                aria-label="Search clients"
                placeholder="Search by name, mobile or email"
                className="h-11 pl-10"
                value={q}
                onChange={(e) => {
                  setQ(e.target.value);
                  setOffset(0);
                }}
              />
            </div>
            <ViewToggle label="Clients view" view={view} onChange={setView} />
          </div>
          <Tabs
            value={stage}
            onValueChange={(v) => {
              setStage(v as ClientStage | "all" | "past" | "lost");
              setOffset(0);
            }}
          >
            <TabsList
              aria-label="Clients by booking stage"
              className="max-w-full flex-wrap justify-start gap-1.5 bg-transparent p-0 ring-0 group-data-horizontal/tabs:h-auto"
            >
              <TabsTrigger
                className="border-line bg-surface text-ink-soft data-active:bg-oxblood data-active:text-paper h-auto min-h-11 flex-none rounded-full px-3 data-active:font-bold sm:min-h-9"
                value="all"
              >
                All
              </TabsTrigger>
              <TabsTrigger
                className="border-line bg-surface text-ink-soft data-active:bg-oxblood data-active:text-paper h-auto min-h-11 flex-none rounded-full px-3 data-active:font-bold sm:min-h-9"
                value="booked"
              >
                Booked
              </TabsTrigger>
              <TabsTrigger
                className="border-line bg-surface text-ink-soft data-active:bg-oxblood data-active:text-paper h-auto min-h-11 flex-none rounded-full px-3 data-active:font-bold sm:min-h-9"
                value="query"
              >
                Queries
              </TabsTrigger>
              <TabsTrigger
                className="border-line bg-surface text-ink-soft data-active:bg-oxblood data-active:text-paper h-auto min-h-11 flex-none rounded-full px-3 data-active:font-bold sm:min-h-9"
                value="cancelled"
              >
                Cancelled
              </TabsTrigger>
              <TabsTrigger
                className="border-line bg-surface text-ink-soft data-active:bg-oxblood data-active:text-paper h-auto min-h-11 flex-none rounded-full px-3 data-active:font-bold sm:min-h-9"
                value="none"
              >
                No bookings
              </TabsTrigger>
              <TabsTrigger
                className="border-line bg-surface text-ink-soft data-active:bg-oxblood data-active:text-paper h-auto min-h-11 flex-none rounded-full px-3 data-active:font-bold sm:min-h-9"
                value="past"
              >
                Past clients
              </TabsTrigger>
              <TabsTrigger
                className="border-line bg-surface text-ink-soft data-active:bg-oxblood data-active:text-paper h-auto min-h-11 flex-none rounded-full px-3 data-active:font-bold sm:min-h-9"
                value="lost"
              >
                Lost
              </TabsTrigger>
            </TabsList>
          </Tabs>
        </div>
        {query.isPending ? <RowsSkeleton /> : null}
        {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}
        {query.data?.items.length === 0 ? (
          q || stage !== "all" ? (
            <EmptyState
              tone="info"
              title="No clients match"
              body={
                stage !== "all"
                  ? "Nobody in this group. Pick All to see every client."
                  : "Check the spelling or search by mobile number."
              }
            />
          ) : (
            <EmptyState
              tone="info"
              title="No clients yet"
              body="Add the families you work with. You can also add a client while creating a booking."
              action={
                writable ? <Button onClick={() => setDialog({ open: true })}>Add client</Button> : undefined
              }
            />
          )
        ) : null}
        {query.data && query.data.items.length > 0 ? (
          <>
            <RecordList
              label="Clients"
              view={view}
              columns={{ labels: ["Client", "Bookings", "Contact"], grid: "md:grid-cols-[1fr_1fr_1.5fr]" }}
            >
              {query.data.items.map((c) => (
                <li
                  key={c.id}
                  className="flex min-w-0 flex-col group-data-[view=list]/records:grid group-data-[view=list]/records:gap-3 group-data-[view=list]/records:md:grid-cols-[1fr_1fr_1.5fr] group-data-[view=list]/records:md:items-center"
                >
                  <div className="flex items-start gap-3">
                    <span
                      aria-hidden
                      className={cn(
                        "grid size-10 shrink-0 place-items-center rounded-full text-sm font-semibold group-data-[view=list]/records:size-9",
                        TONE_TILE.info,
                      )}
                    >
                      {initials(formatDisplayName(c.full_name))}
                    </span>
                    <div className="min-w-0 flex-1">
                      <h2 className="text-ink text-lg leading-snug font-bold wrap-anywhere">
                        <Link href={`/clients/${c.id}`} className="hover:underline">
                          {formatDisplayName(c.full_name)}
                        </Link>
                      </h2>
                      {c.city ? (
                        <p className="text-ink-muted text-caption mt-0.5 flex items-center gap-1 wrap-anywhere">
                          <MapPin aria-hidden className="size-3.5 shrink-0" />
                          {c.city}
                        </p>
                      ) : null}
                    </div>
                    {writable ? (
                      <RowActions
                        label={`Actions for ${c.full_name}`}
                        actions={[
                          { label: "Edit", onSelect: () => setDialog({ open: true, client: c }) },
                          { label: "Delete", destructive: true, onSelect: () => setDeleting(c) },
                        ]}
                      />
                    ) : null}
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5 group-data-[view=cards]/records:mb-4 group-data-[view=list]/records:mt-0">
                    {c.status === "lost" ? <Badge variant="danger">Lost</Badge> : null}
                    {c.status === "past" ? <Badge variant="neutral">Past client</Badge> : null}
                    {c.booked ? <Badge variant="success">{c.booked} booked</Badge> : null}
                    {c.queries ? (
                      <Badge variant="warning">
                        {c.queries} {c.queries === 1 ? "query" : "queries"}
                      </Badge>
                    ) : null}
                    {c.closed ? <Badge variant="neutral">{c.closed} cancelled</Badge> : null}
                    {!c.booked && !c.queries && !c.closed ? (
                      <Badge variant="neutral">No bookings</Badge>
                    ) : null}
                  </div>
                  {/* Contact sits at the foot of the card, so cards in a row line up. */}
                  <div className="border-line text-ink-soft mt-auto space-y-1 border-t pt-3 text-sm group-data-[view=list]/records:mt-0 group-data-[view=list]/records:md:border-0 group-data-[view=list]/records:md:pt-0">
                    {c.phone ? (
                      <PhoneActions phone={c.phone} display={displayPhone(c.phone)} name={c.full_name} />
                    ) : null}
                    {c.email ? (
                      <a
                        className="hover:text-ink flex min-w-0 items-center gap-1.5 hover:underline"
                        href={`mailto:${c.email}`}
                      >
                        <Mail aria-hidden className="size-3.5 shrink-0" />
                        <span className="truncate">{c.email}</span>
                      </a>
                    ) : null}
                    {!c.phone && !c.email ? <p className="text-ink-muted">No contact details</p> : null}
                    {/* The card's one action, in gold so it never competes with the page's primary. */}
                    <Link
                      href={`/clients/${c.id}`}
                      aria-label={`Open ${formatDisplayName(c.full_name)}`}
                      className={cn(
                        buttonVariants({ variant: "card", size: "sm" }),
                        "mt-3 w-full group-data-[view=list]/records:hidden",
                      )}
                    >
                      Open client
                      <ArrowRight aria-hidden />
                    </Link>
                  </div>
                </li>
              ))}
            </RecordList>
            {query.data.total > PAGE ? (
              <nav aria-label="Pages" className="text-ink-soft flex items-center justify-between text-sm">
                <span className="tabular-nums">
                  {offset + 1} to {Math.min(offset + PAGE, query.data.total)} of {query.data.total}
                </span>
                <span className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={offset === 0}
                    onClick={() => setOffset(offset - PAGE)}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={offset + PAGE >= query.data.total}
                    onClick={() => setOffset(offset + PAGE)}
                  >
                    Next
                  </Button>
                </span>
              </nav>
            ) : null}
          </>
        ) : null}
      </div>

      <ImportClientsDialog open={importing} onOpenChange={setImporting} />
      <ClientDialog
        open={dialog.open}
        client={dialog.client}
        onOpenChange={(open) => setDialog((s) => ({ ...s, open }))}
      />
      <AlertDialog open={deleting !== null} onOpenChange={(open) => !open && setDeleting(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete {deleting?.full_name}?</AlertDialogTitle>
            <AlertDialogDescription>
              This removes the client record permanently. Clients with bookings can&apos;t be deleted.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep client</AlertDialogCancel>
            <AlertDialogAction className="bg-danger hover:bg-danger/90 text-white" onClick={confirmDelete}>
              Delete client
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </PageContainer>
  );
}
