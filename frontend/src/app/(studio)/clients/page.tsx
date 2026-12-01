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
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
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
  const [stage, setStage] = useState<ClientStage | "all">("all");
  const query = useClients(q, offset, PAGE, stage === "all" ? undefined : stage);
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
        <div className="flex flex-wrap items-center gap-2">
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
              setStage(v as ClientStage | "all");
              setOffset(0);
            }}
          >
            <TabsList aria-label="Clients by booking stage">
              <TabsTrigger value="all">All</TabsTrigger>
              <TabsTrigger value="booked">Booked</TabsTrigger>
              <TabsTrigger value="query">Queries</TabsTrigger>
              <TabsTrigger value="cancelled">Cancelled</TabsTrigger>
              <TabsTrigger value="none">No bookings</TabsTrigger>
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
            <Panel flush>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Name</TableHead>
                    <TableHead>Mobile</TableHead>
                    <TableHead className="hidden md:table-cell">Email</TableHead>
                    <TableHead className="hidden sm:table-cell">City</TableHead>
                    {writable ? (
                      <TableHead className="w-0">
                        <span className="sr-only">Actions</span>
                      </TableHead>
                    ) : null}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {query.data.items.map((c) => (
                    <TableRow key={c.id}>
                      <TableCell className="text-ink font-medium">
                        <Link href={`/clients/${c.id}`} className="hover:underline">
                          {c.full_name}
                        </Link>
                        <span className="mt-1 flex flex-wrap gap-1">
                          {c.booked ? (
                            <Badge variant="success">{c.booked > 1 ? `${c.booked} booked` : "Booked"}</Badge>
                          ) : null}
                          {c.queries ? (
                            <Badge variant="warning">
                              {c.queries > 1 ? `${c.queries} queries` : "Query"}
                            </Badge>
                          ) : null}
                          {c.closed ? (
                            <Badge variant="neutral">
                              {c.closed > 1 ? `${c.closed} cancelled` : "Cancelled"}
                            </Badge>
                          ) : null}
                        </span>
                      </TableCell>
                      <TableCell className="tabular-nums">
                        {c.phone ? (
                          <PhoneActions phone={c.phone} display={displayPhone(c.phone)} name={c.full_name} />
                        ) : (
                          <span className="text-ink-muted">—</span>
                        )}
                      </TableCell>
                      <TableCell className="hidden md:table-cell">
                        {c.email ?? <span className="text-ink-muted">—</span>}
                      </TableCell>
                      <TableCell className="hidden sm:table-cell">
                        {c.city ?? <span className="text-ink-muted">—</span>}
                      </TableCell>
                      {writable ? (
                        <TableCell className="text-right">
                          <RowActions
                            label={`Actions for ${c.full_name}`}
                            actions={[
                              { label: "Edit", onSelect: () => setDialog({ open: true, client: c }) },
                              { label: "Delete", destructive: true, onSelect: () => setDeleting(c) },
                            ]}
                          />
                        </TableCell>
                      ) : null}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Panel>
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
