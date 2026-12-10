"use client";

import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan } from "@/features/auth/me-context";
import { categoryLabel, METHOD_LABELS, useExpenses, useRefreshBilling } from "@/features/billing/api";
import { ExpenseDialog } from "@/features/billing/dialogs";
import { Overheads } from "@/features/billing/overheads";
import { useBillingRange, useRangePaging } from "@/features/billing/date-range";
import { Pager, TABLE_FIGURE } from "@/features/billing/parts";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

const PAGE = 50;

export default function ExpensesPage() {
  const can = useCan();
  const range = useBillingRange();
  const [offset, setOffset] = useRangePaging(range);
  const [dialog, setDialog] = useState<{ open: boolean; expense?: S["ExpenseOut"] }>({ open: false });
  const query = useExpenses({ offset, start: range.start, end: range.end });
  const refresh = useRefreshBilling();
  const manage = can("billing.manage");

  async function remove(e: S["ExpenseOut"]) {
    try {
      await call(
        api.DELETE("/api/v1/billing/expenses/{expense_id}", { params: { path: { expense_id: e.id } } }),
      );
      refresh();
      toast.success("Expense deleted");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Couldn't delete the expense.");
    }
  }

  return (
    <div className="space-y-section">
      <Section tone="gold">
        {query.isPending ? <RowsSkeleton /> : null}
        {query.isError ? <ErrorState error={query.error} onRetry={() => query.refetch()} /> : null}
        {query.data?.items.length === 0 ? (
          <EmptyState
            tone="gold"
            title="No expenses yet"
            body="Add travel, rentals, crew payments and other costs with Add expense. Link them to a booking to see what each wedding cost."
          />
        ) : null}
        {query.data && query.data.items.length > 0 ? (
          <>
            <Panel flush>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead>Category</TableHead>
                    <TableHead>Paid to</TableHead>
                    <TableHead>Booking</TableHead>
                    <TableHead className="text-right">Amount</TableHead>
                    {manage ? (
                      <TableHead className="w-12">
                        <span className="sr-only">Actions</span>
                      </TableHead>
                    ) : null}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {query.data.items.map((e) => (
                    <TableRow key={e.id}>
                      <TableCell className="text-ink-soft">{formatDate(e.spent_on)}</TableCell>
                      <TableCell className="text-ink">{categoryLabel(e)}</TableCell>
                      <TableCell>
                        {e.payee_name ?? "—"}
                        <span className="text-ink-muted text-caption block">{METHOD_LABELS[e.method]}</span>
                      </TableCell>
                      <TableCell>
                        {e.order_id ? (
                          <Link className="hover:underline" href={`/bookings/${e.order_id}`}>
                            {e.order_title}
                          </Link>
                        ) : (
                          <span className="text-ink-soft">General</span>
                        )}
                      </TableCell>
                      <TableCell className={cn(TABLE_FIGURE, "text-ink")}>
                        {formatPaise(e.amount_paise)}
                      </TableCell>
                      {manage ? (
                        <TableCell className="text-right">
                          <RowActions
                            label={`Actions for ${categoryLabel(e)} on ${formatDate(e.spent_on)}`}
                            actions={[
                              { label: "Edit", onSelect: () => setDialog({ open: true, expense: e }) },
                              { label: "Delete", destructive: true, onSelect: () => remove(e) },
                            ]}
                          />
                        </TableCell>
                      ) : null}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Panel>
            <Pager offset={offset} pageSize={PAGE} total={query.data.total} onChange={setOffset} />
          </>
        ) : null}
        <ExpenseDialog
          open={dialog.open}
          expense={dialog.expense}
          onOpenChange={(open) => setDialog((s) => ({ ...s, open }))}
        />
      </Section>
      <Overheads manage={manage} />
    </div>
  );
}
