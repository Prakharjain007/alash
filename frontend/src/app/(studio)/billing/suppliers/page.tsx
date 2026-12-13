"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { Field } from "@/components/shared/form-layout";
import { PhoneActions } from "@/components/shared/phone-actions";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useCan } from "@/features/auth/me-context";
import { useSuppliers } from "@/features/billing/api";
import { displayPhone } from "@/features/clients/people";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatPaise } from "@/lib/format";
import { useRegion } from "@/lib/region";

type Supplier = S["SupplierOut"];

function SupplierDialog({
  supplier,
  open,
  onOpenChange,
}: {
  supplier?: Supplier;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const qc = useQueryClient();
  const { gst } = useRegion();
  const [form, setForm] = useState({
    name: supplier?.name ?? "",
    category: supplier?.category ?? "",
    phone: supplier?.phone ?? "",
    gstin: supplier?.gstin ?? "",
    notes: supplier?.notes ?? "",
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));

  async function save() {
    setBusy(true);
    setError(null);
    const body = {
      name: form.name.trim(),
      category: form.category.trim() || null,
      phone: form.phone.trim() || null,
      gstin: form.gstin.trim() || null,
      notes: form.notes.trim() || null,
    };
    try {
      if (supplier)
        await call(
          api.PUT("/api/v1/billing/suppliers/{supplier_id}", {
            params: { path: { supplier_id: supplier.id } },
            body,
          }),
        );
      else await call(api.POST("/api/v1/billing/suppliers", { body }));
      await qc.invalidateQueries({ queryKey: ["billing", "suppliers"] });
      toast.success(supplier ? "Supplier updated" : "Supplier added");
      onOpenChange(false);
    } catch (e) {
      setError(e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : "Couldn't save.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{supplier ? "Edit supplier" : "Add supplier"}</DialogTitle>
          <DialogDescription>
            Pick them when you add an expense, to see what you spend with each.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Name" required htmlFor="sup-name">
              <Input
                id="sup-name"
                value={form.name}
                maxLength={160}
                onChange={(e) => set("name", e.target.value)}
              />
            </Field>
            <Field label="What they supply" htmlFor="sup-cat" hint="e.g. Albums, Rentals, Editing">
              <Input
                id="sup-cat"
                value={form.category}
                maxLength={60}
                onChange={(e) => set("category", e.target.value)}
              />
            </Field>
            <Field label="Phone" htmlFor="sup-phone">
              <Input
                id="sup-phone"
                type="tel"
                value={form.phone}
                maxLength={20}
                onChange={(e) => set("phone", e.target.value)}
              />
            </Field>
            {gst ? (
              <Field label="GSTIN" htmlFor="sup-gstin" hint="Their bills then count as input tax credit">
                <Input
                  id="sup-gstin"
                  value={form.gstin}
                  maxLength={15}
                  className="uppercase"
                  onChange={(e) => set("gstin", e.target.value)}
                />
              </Field>
            ) : null}
          </div>
          <Field label="Notes" htmlFor="sup-notes">
            <Input
              id="sup-notes"
              value={form.notes}
              maxLength={500}
              onChange={(e) => set("notes", e.target.value)}
            />
          </Field>
        </div>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button type="button" disabled={busy || !form.name.trim()} onClick={save}>
            {busy ? "Saving…" : "Save supplier"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** Billing, Suppliers: who the studio buys from and what it spends with each. */
export default function SuppliersPage() {
  const suppliers = useSuppliers();
  const qc = useQueryClient();
  const can = useCan();
  const writable = can("billing.manage");
  const [editing, setEditing] = useState<Supplier | "new" | null>(null);

  async function archive(s: Supplier) {
    try {
      await call(
        api.DELETE("/api/v1/billing/suppliers/{supplier_id}", { params: { path: { supplier_id: s.id } } }),
      );
      await qc.invalidateQueries({ queryKey: ["billing", "suppliers"] });
      toast.success(`${s.name} removed from your list. Past expenses keep their name.`);
    } catch (e) {
      showError(e, "Couldn't remove the supplier.");
    }
  }

  return (
    <section aria-labelledby="suppliers-title" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="suppliers-title" className="text-ink text-section font-semibold">
            Suppliers
          </h2>
          <p className="text-ink-soft text-sm">Album printers, rentals, editors: what you spend with each.</p>
        </div>
        {writable ? (
          <Button variant="outline" onClick={() => setEditing("new")}>
            <Plus data-icon="inline-start" aria-hidden /> Add supplier
          </Button>
        ) : null}
      </div>
      {suppliers.isPending ? <RowsSkeleton rows={4} /> : null}
      {suppliers.isError ? <ErrorState error={suppliers.error} onRetry={() => suppliers.refetch()} /> : null}
      {suppliers.data?.length === 0 ? (
        <EmptyState
          tone="gold"
          title="No suppliers yet"
          body="Add the people and shops you buy from, then pick them on expenses."
        />
      ) : null}
      {suppliers.data?.length ? (
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Supplier</TableHead>
                <TableHead className="hidden md:table-cell">Mobile</TableHead>
                <TableHead className="hidden w-0 md:table-cell">Contact</TableHead>
                <TableHead className="hidden text-right sm:table-cell">Bills</TableHead>
                <TableHead className="text-right">This month</TableHead>
                <TableHead className="hidden text-right sm:table-cell">All time</TableHead>
                <TableHead className="w-0">
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {suppliers.data.map((s) => (
                <TableRow key={s.id}>
                  <TableCell>
                    <p className="text-ink font-medium">{s.name}</p>
                    <p className="text-ink-muted text-caption">
                      {[s.category, s.gstin ? `GSTIN ${s.gstin}` : null].filter(Boolean).join(" · ") || "—"}
                    </p>
                  </TableCell>
                  <TableCell className="hidden md:table-cell">
                    {s.phone ? displayPhone(s.phone) : <span className="text-ink-muted">—</span>}
                  </TableCell>
                  <TableCell className="hidden md:table-cell">
                    {s.phone ? <PhoneActions phone={s.phone} name={s.name} className="-ml-2" /> : null}
                  </TableCell>
                  <TableCell className="hidden text-right tabular-nums sm:table-cell">{s.bills}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatPaise(s.this_month_paise)}</TableCell>
                  <TableCell className="hidden text-right tabular-nums sm:table-cell">
                    {formatPaise(s.lifetime_paise)}
                  </TableCell>
                  <TableCell className="text-right">
                    {writable ? (
                      <RowActions
                        label={s.name}
                        actions={[
                          { label: "Edit", onSelect: () => setEditing(s) },
                          { label: "Remove", destructive: true, onSelect: () => archive(s) },
                        ]}
                      />
                    ) : null}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Panel>
      ) : null}
      {editing ? (
        <SupplierDialog
          key={editing === "new" ? "new" : editing.id}
          supplier={editing === "new" ? undefined : editing}
          open
          onOpenChange={(o) => !o && setEditing(null)}
        />
      ) : null}
    </section>
  );
}
