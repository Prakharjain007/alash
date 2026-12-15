"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Repeat, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { Field } from "@/components/shared/form-layout";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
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
import { NativeSelect } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatDate, formatPaise, paiseToRupeesInput, rupeesToPaise, toIsoDate } from "@/lib/format";
import { DatePicker } from "@/components/shared/date-picker";

import {
  CATEGORY_LABELS,
  categoryFields,
  categoryLabel,
  categoryValue,
  useExpenseCategories,
  useOverheads,
} from "./api";

const fail = (fallback: string) => (e: unknown) => showError(e, fallback);

/** The category picker: built-in categories, then the studio's own. */
function CategorySelect({
  id,
  value,
  onChange,
}: {
  id: string;
  value: string;
  onChange: (v: string) => void;
}) {
  const own = useExpenseCategories();
  return (
    <NativeSelect id={id} value={value} onChange={(e) => onChange(e.target.value)}>
      {Object.entries(CATEGORY_LABELS)
        .filter(([key]) => key !== "crew" && key !== "team")
        .map(([key, label]) => (
          <option key={key} value={key}>
            {label}
          </option>
        ))}
      {(own.data ?? []).map((c) => (
        <option key={c.id} value={`custom:${c.id}`}>
          {c.name}
        </option>
      ))}
    </NativeSelect>
  );
}

function OverheadDialog({
  overhead,
  onOpenChange,
}: {
  overhead?: S["OverheadOut"];
  onOpenChange: (open: boolean) => void;
}) {
  const qc = useQueryClient();
  const [name, setName] = useState(overhead?.name ?? "");
  const [category, setCategory] = useState(overhead ? categoryValue(overhead) : "rent");
  const [amount, setAmount] = useState(paiseToRupeesInput(overhead?.amount_paise));
  const [starts, setStarts] = useState(overhead?.starts_on ?? toIsoDate(new Date()));
  const [ends, setEnds] = useState(overhead?.ends_on ?? "");
  const [busy, setBusy] = useState(false);
  const paise = rupeesToPaise(amount);

  async function save() {
    setBusy(true);
    const body: S["OverheadIn"] = {
      name: name.trim(),
      ...categoryFields(category),
      amount_paise: paise ?? 0,
      starts_on: starts,
      ends_on: ends || null,
    };
    try {
      if (overhead)
        await call(
          api.PUT("/api/v1/billing/overheads/{overhead_id}", {
            params: { path: { overhead_id: overhead.id } },
            body,
          }),
        );
      else await call(api.POST("/api/v1/billing/overheads", { body }));
      await qc.invalidateQueries({ queryKey: ["billing", "overheads"] });
      await qc.invalidateQueries({ queryKey: ["reports"] });
      toast.success(overhead ? "Overhead updated" : "Overhead added");
      onOpenChange(false);
    } catch (e) {
      fail("Couldn't save the overhead.")(e);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{overhead ? "Edit overhead" : "Add a monthly overhead"}</DialogTitle>
          <DialogDescription>
            A cost the studio pays every month, like rent or software. It counts in the studio&apos;s income
            and spending report each month it runs, never against one booking.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Name" required htmlFor="oh-name" className="sm:col-span-2">
            <Input id="oh-name" value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Field label="Category" htmlFor="oh-category">
            <CategorySelect id="oh-category" value={category} onChange={setCategory} />
          </Field>
          <Field label="Per month" required htmlFor="oh-amount">
            <Input
              id="oh-amount"
              inputMode="decimal"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
          </Field>
          <Field label="From" required htmlFor="oh-starts">
            <DatePicker id="oh-starts" value={starts} onChange={setStarts} />
          </Field>
          <Field label="Until" htmlFor="oh-ends" hint="Leave empty if it carries on">
            <DatePicker
              id="oh-ends"
              value={ends}
              fromDate={starts ? new Date(`${starts}T00:00`) : undefined}
              onChange={setEnds}
            />
          </Field>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button disabled={busy || !name.trim() || !paise || !starts} onClick={() => void save()}>
            {overhead ? "Save" : "Add overhead"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** The studio's own expense categories, added beside the built-in ones. */
function OwnCategories() {
  const qc = useQueryClient();
  const own = useExpenseCategories();
  const [name, setName] = useState("");
  const refresh = () => qc.invalidateQueries({ queryKey: ["billing", "expense-categories"] });

  return (
    <Panel className="space-y-3">
      <div>
        <h3 className="text-subsection text-ink font-semibold">Your own categories</h3>
        <p className="text-ink-soft text-sm">Added to the category list for expenses and overheads.</p>
      </div>
      {own.data && own.data.length > 0 ? (
        <ul className="flex flex-wrap gap-2" aria-label="Your own categories">
          {own.data.map((c) => (
            <li
              key={c.id}
              className="bg-surface-sunken text-ink border-line inline-flex items-center gap-1 rounded-full border py-1 pr-1 pl-3 text-sm"
            >
              {c.name}
              <Button
                variant="ghost"
                size="icon-sm"
                aria-label={`Remove ${c.name}`}
                onClick={() =>
                  call(
                    api.DELETE("/api/v1/billing/expense-categories/{category_id}", {
                      params: { path: { category_id: c.id } },
                    }),
                  ).then(refresh, fail("Couldn't remove the category."))
                }
              >
                <X className="size-3.5" aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      ) : null}
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          call(api.POST("/api/v1/billing/expense-categories", { body: { name: name.trim() } })).then(() => {
            setName("");
            void refresh();
          }, fail("Couldn't add the category."));
        }}
      >
        <Field label="New category" htmlFor="own-category" className="min-w-0 flex-1 sm:max-w-xs">
          <Input
            id="own-category"
            placeholder="Drone permits"
            value={name}
            maxLength={60}
            onChange={(e) => setName(e.target.value)}
          />
        </Field>
        <Button type="submit" variant="outline" disabled={!name.trim()}>
          Add category
        </Button>
      </form>
    </Panel>
  );
}

/** Monthly overheads (rent, software, salaries) and the studio's own expense categories. */
export function Overheads({ manage }: { manage: boolean }) {
  const qc = useQueryClient();
  const list = useOverheads();
  const [editing, setEditing] = useState<{ overhead?: S["OverheadOut"] } | null>(null);
  const running = (list.data ?? []).filter((o) => !o.ends_on || o.ends_on >= toIsoDate(new Date()));

  return (
    <Section
      id="overheads"
      icon={Repeat}
      tone="gold"
      title="Monthly overheads"
      description="Costs the studio pays every month. They count in Reports, Studio income and spending."
      actions={
        manage ? (
          <Button variant="outline" onClick={() => setEditing({})}>
            Add overhead
          </Button>
        ) : null
      }
    >
      {list.isPending ? <RowsSkeleton rows={2} /> : null}
      {list.isError ? <ErrorState error={list.error} onRetry={() => list.refetch()} /> : null}
      {list.data?.length === 0 ? (
        <EmptyState
          tone="gold"
          title="No overheads yet"
          body="Add rent, software and other monthly costs once, and every month's report includes them."
        />
      ) : null}
      {list.data && list.data.length > 0 ? (
        <Panel flush>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead className="hidden sm:table-cell">Category</TableHead>
                <TableHead className="hidden md:table-cell">Runs</TableHead>
                <TableHead className="text-right">Per month</TableHead>
                {manage ? (
                  <TableHead className="w-12">
                    <span className="sr-only">Actions</span>
                  </TableHead>
                ) : null}
              </TableRow>
            </TableHeader>
            <TableBody>
              {list.data.map((o) => (
                <TableRow key={o.id}>
                  <TableCell className="text-ink font-medium">{o.name}</TableCell>
                  <TableCell className="text-ink-soft hidden sm:table-cell">{categoryLabel(o)}</TableCell>
                  <TableCell className="text-ink-soft hidden md:table-cell">
                    From {formatDate(o.starts_on)}
                    {o.ends_on ? ` to ${formatDate(o.ends_on)}` : ""}
                  </TableCell>
                  <TableCell className="text-right font-medium tabular-nums">
                    {formatPaise(o.amount_paise)}
                  </TableCell>
                  {manage ? (
                    <TableCell>
                      <RowActions
                        label={`Actions for ${o.name}`}
                        actions={[
                          { label: "Edit", onSelect: () => setEditing({ overhead: o }) },
                          {
                            label: "Delete",
                            destructive: true,
                            onSelect: () =>
                              call(
                                api.DELETE("/api/v1/billing/overheads/{overhead_id}", {
                                  params: { path: { overhead_id: o.id } },
                                }),
                              ).then(() => {
                                toast.success("Overhead deleted");
                                void qc.invalidateQueries({ queryKey: ["billing", "overheads"] });
                                void qc.invalidateQueries({ queryKey: ["reports"] });
                              }, fail("Couldn't delete the overhead.")),
                          },
                        ]}
                      />
                    </TableCell>
                  ) : null}
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <p className="text-ink-soft border-line border-t px-5 py-3 text-sm">
            Running now:{" "}
            <span className="text-ink font-semibold tabular-nums">
              {formatPaise(running.reduce((sum, o) => sum + o.amount_paise, 0))}
            </span>{" "}
            a month
          </p>
        </Panel>
      ) : null}
      {manage ? <OwnCategories /> : null}
      {editing ? <OverheadDialog overhead={editing.overhead} onOpenChange={() => setEditing(null)} /> : null}
    </Section>
  );
}
