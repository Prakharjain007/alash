"use client";

import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { PhoneActions } from "@/components/shared/phone-actions";
import { RowActions } from "@/components/shared/row-actions";
import { Stat, StatGroup } from "@/components/shared/stat";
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
import { ApiError } from "@/lib/api/errors";

const PAGE = 25;

export default function ClientsPage() {
  const can = useCan();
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
      toast.error(e instanceof ApiError ? e.message : "Couldn't delete the client.");
    }
  }

  return (
    <PageContainer>
      <PageHeader
        title="Clients"
        description="Families you shoot for, with their bookings, tasks and account book."
        actions={
          <>
            <a
              href="/api/v1/exports/clients.xlsx"
              download
              className={buttonVariants({ variant: "outline" })}
            >
              Export to Excel
            </a>
            {writable ? (
              <Button variant="outline" onClick={() => setImporting(true)}>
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
        <div role="group" aria-label="Client filters" className="border-line bg-surface flex flex-wrap items-center gap-2 rounded-xl border p-3">
          <Input
            type="search"
            aria-label="Search clients"
            placeholder="Search by name, mobile or email"
            className="max-w-sm"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setOffset(0);
            }}
          />
          <Tabs
            value={stage}
            onValueChange={(v) => {
              setStage(v as ClientStage | "all" | "past" | "lost");
              setOffset(0);
            }}
          >
            <TabsList aria-label="Clients by booking stage">
              <TabsTrigger value="all">All</TabsTrigger>
              <TabsTrigger value="booked">Booked</TabsTrigger>
              <TabsTrigger value="query">Queries</TabsTrigger>
              <TabsTrigger value="cancelled">Cancelled</TabsTrigger>
              <TabsTrigger value="none">No bookings</TabsTrigger>
              <TabsTrigger value="past">Past clients</TabsTrigger>
              <TabsTrigger value="lost">Lost</TabsTrigger>
            </TabsList>
          </Tabs>
        </div>
        {query.isPending ? <RowsSkeleton /> : null}
        {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}
        {query.data?.items.length === 0 ? (
          q || stage !== "all" ? (
            <EmptyState
              title="No clients match"
              body={
                stage !== "all"
                  ? "Nobody in this group. Pick All to see every client."
                  : "Check the spelling or search by mobile number."
              }
            />
          ) : (
            <EmptyState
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
            <ul aria-label="Clients" className="grid gap-3 xl:grid-cols-2">
              {query.data.items.map((c) => (
                <li key={c.id} className="min-w-0">
                  <Panel className="flex h-full flex-col gap-4">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h2 className="text-ink text-base font-semibold wrap-anywhere">
                          <Link href={`/clients/${c.id}`} className="text-champagne-deep underline decoration-line-strong underline-offset-4 hover:decoration-current">
                            {c.full_name}
                          </Link>
                        </h2>
                        {c.city ? <p className="text-ink-soft mt-1 text-sm wrap-anywhere">{c.city}</p> : null}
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
                    {c.phone || c.email ? (
                      <div className="bg-surface-sunken flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg p-3 text-sm">
                        {c.phone ? <PhoneActions phone={c.phone} display={displayPhone(c.phone)} name={c.full_name} /> : null}
                        {c.email ? <a href={`mailto:${c.email}`} className="text-ink-soft wrap-anywhere underline underline-offset-4">{c.email}</a> : null}
                      </div>
                    ) : null}
                    <div className="mt-auto flex flex-wrap gap-1">
                      {c.status === "lost" ? <Badge variant="danger">Lost</Badge> : null}
                      {c.status === "past" ? <Badge variant="neutral">Past client</Badge> : null}
                      {c.booked ? <Badge variant="success">{c.booked > 1 ? `${c.booked} booked` : "Booked"}</Badge> : null}
                      {c.queries ? <Badge variant="warning">{c.queries > 1 ? `${c.queries} queries` : "Query"}</Badge> : null}
                      {c.closed ? <Badge variant="neutral">{c.closed > 1 ? `${c.closed} cancelled` : "Cancelled"}</Badge> : null}
                    </div>
                  </Panel>
                </li>
              ))}
            </ul>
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
