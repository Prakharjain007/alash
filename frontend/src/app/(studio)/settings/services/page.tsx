"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { ListChecks } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { AiFillButton } from "@/components/shared/ai-fill";
import { Field } from "@/components/shared/form-layout";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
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
import { useCan } from "@/features/auth/me-context";
import { useRemoveService, useSaveService, useServices } from "@/features/packages/api";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatPaise, paiseToRupeesInput, rupeesToPaise } from "@/lib/format";

const KIND_LABEL: Record<S["ServiceOut"]["kind"], string> = {
  service: "Service",
  deliverable: "Deliverable",
  add_on: "Add-on",
};

const optionalMoney = z
  .string()
  .trim()
  .refine((v) => v === "" || rupeesToPaise(v) !== null, "Enter an amount in rupees, e.g. 4000");
const schema = z.object({
  name: z.string().trim().min(1, "Name it").max(120),
  kind: z.enum(["service", "deliverable", "add_on"]),
  cost: optionalMoney,
  price: optionalMoney,
  unit: z.string().trim().max(30),
});
type Values = z.infer<typeof schema>;

function ServiceDialog({
  item,
  open,
  onOpenChange,
}: {
  item?: S["ServiceOut"];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        {open ? <ServiceForm item={item} onDone={() => onOpenChange(false)} /> : null}
      </DialogContent>
    </Dialog>
  );
}

function ServiceForm({ item, onDone }: { item?: S["ServiceOut"]; onDone: () => void }) {
  const save = useSaveService();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: item?.name ?? "",
      kind: item?.kind ?? "service",
      cost: item?.cost_paise != null ? paiseToRupeesInput(item.cost_paise) : "",
      price: item?.price_paise != null ? paiseToRupeesInput(item.price_paise) : "",
      unit: item?.unit ?? "",
    },
  });
  const errors = form.formState.errors;
  const onSubmit = form.handleSubmit(async (v) => {
    setError(null);
    try {
      await save.mutateAsync({
        id: item?.id,
        body: {
          name: v.name,
          kind: v.kind,
          cost_paise: v.cost ? rupeesToPaise(v.cost) : null,
          price_paise: v.price ? rupeesToPaise(v.price) : null,
          unit: v.unit || null,
        },
      });
      toast.success(item ? "Saved" : `${v.name} added to your price list`);
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save it.");
    }
  });
  return (
    <>
      <DialogHeader>
        <DialogTitle>{item ? `Edit ${item.name}` : "Add to your price list"}</DialogTitle>
        <DialogDescription>
          The cost is what it costs you (a crew member&apos;s fee, the album printer). Only people who see
          money see it, as the margin in the quotation maker. It never prints.
        </DialogDescription>
      </DialogHeader>
      <form id="service-form" noValidate onSubmit={onSubmit} className="space-y-4">
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_10rem]">
          <Field label="Name" required htmlFor="svc-name" error={errors.name?.message}>
            <Input id="svc-name" placeholder="e.g. Candid photographer" {...form.register("name")} />
          </Field>
          <Field label="Type" htmlFor="svc-kind">
            <NativeSelect id="svc-kind" {...form.register("kind")}>
              {Object.entries(KIND_LABEL).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </NativeSelect>
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Your cost (₹)" htmlFor="svc-cost" error={errors.cost?.message}>
            <Input id="svc-cost" inputMode="decimal" {...form.register("cost")} />
          </Field>
          <Field label="Usual price (₹)" htmlFor="svc-price" error={errors.price?.message}>
            <Input id="svc-price" inputMode="decimal" {...form.register("price")} />
          </Field>
          <Field label="Per" htmlFor="svc-unit" hint="e.g. day, sheet">
            <Input id="svc-unit" {...form.register("unit")} />
          </Field>
        </div>
      </form>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          Cancel
        </Button>
        <Button
          type="submit"
          form="service-form"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Saving…" : item ? "Save" : "Add"}
        </Button>
      </DialogFooter>
    </>
  );
}

export default function PriceListPage() {
  const can = useCan();
  const services = useServices();
  const remove = useRemoveService();
  const save = useSaveService();
  const [dialog, setDialog] = useState<{ open: boolean; item?: S["ServiceOut"] }>({ open: false });
  const manage = can("studio.manage");
  const money = can("finance.read");

  return (
    <>
      <PageHeader
        title="Services and rates"
        description="What each service, deliverable and add-on costs you and what you usually charge. The quotation maker shows your margin from it, and suggests these names."
        actions={
          manage ? (
            <AiFillButton
              kind="services"
              onDraft={async (d) => {
                let added = 0;
                for (const line of d.services?.services ?? []) {
                  try {
                    await save.mutateAsync({
                      body: {
                        name: line.name.slice(0, 120),
                        kind: line.kind ?? "service",
                        price_paise: line.price_rupees ? Math.round(line.price_rupees * 100) : null,
                        unit: line.unit?.slice(0, 30) ?? null,
                      },
                    });
                    added += 1;
                  } catch {
                    // Already on the list (or unreadable): leave it for the studio to add by hand.
                  }
                }
                toast.success(
                  added ? `${added} added to your price list. Check the prices.` : "Nothing new to add.",
                );
              }}
            />
          ) : null
        }
      />
      <Section
        icon={ListChecks}
        id="price-list"
        title="Your price list"
        actions={manage ? <Button onClick={() => setDialog({ open: true })}>Add item</Button> : null}
      >
        {services.isPending ? <RowsSkeleton rows={3} /> : null}
        {services.isError ? <ErrorState error={services.error} onRetry={() => services.refetch()} /> : null}
        {!services.data ? null : services.data.length === 0 ? (
          <EmptyState
            title="Nothing on your price list yet"
            body="Add what you offer, like Candid photographer, Drone or a 40-sheet album, with what it costs you."
            action={manage ? <Button onClick={() => setDialog({ open: true })}>Add item</Button> : undefined}
          />
        ) : (
          <Panel flush>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead className="hidden sm:table-cell">Type</TableHead>
                  {money ? <TableHead className="text-right">Your cost</TableHead> : null}
                  {money ? <TableHead className="text-right">Usual price</TableHead> : null}
                  {money ? <TableHead className="hidden text-right md:table-cell">Margin</TableHead> : null}
                  {manage ? (
                    <TableHead className="w-0">
                      <span className="sr-only">Actions</span>
                    </TableHead>
                  ) : null}
                </TableRow>
              </TableHeader>
              <TableBody>
                {services.data.map((s) => {
                  const margin =
                    s.cost_paise != null && s.price_paise != null && s.price_paise > 0
                      ? s.price_paise - s.cost_paise
                      : null;
                  const per = s.unit ? ` ${s.unit.startsWith("per") ? s.unit : `per ${s.unit}`}` : "";
                  return (
                    <TableRow key={s.id}>
                      <TableCell className="text-ink font-medium">{s.name}</TableCell>
                      <TableCell className="hidden sm:table-cell">
                        <Badge variant="neutral">{KIND_LABEL[s.kind]}</Badge>
                      </TableCell>
                      {money ? (
                        <TableCell className="text-right tabular-nums">
                          {s.cost_paise != null ? (
                            formatPaise(s.cost_paise) + per
                          ) : (
                            <span className="text-ink-muted">—</span>
                          )}
                        </TableCell>
                      ) : null}
                      {money ? (
                        <TableCell className="text-right tabular-nums">
                          {s.price_paise != null ? (
                            formatPaise(s.price_paise) + per
                          ) : (
                            <span className="text-ink-muted">—</span>
                          )}
                        </TableCell>
                      ) : null}
                      {money ? (
                        <TableCell className="hidden text-right tabular-nums md:table-cell">
                          {margin !== null ? (
                            <span className={margin < 0 ? "text-danger" : "text-ink"}>
                              {formatPaise(margin)} ({Math.round((margin * 100) / s.price_paise!)}%)
                            </span>
                          ) : (
                            <span className="text-ink-muted">—</span>
                          )}
                        </TableCell>
                      ) : null}
                      {manage ? (
                        <TableCell className="text-right">
                          <RowActions
                            label={`Actions for ${s.name}`}
                            actions={[
                              { label: "Edit", onSelect: () => setDialog({ open: true, item: s }) },
                              {
                                label: "Remove",
                                destructive: true,
                                onSelect: () =>
                                  remove
                                    .mutateAsync(s.id)
                                    .then(() => toast.success(`${s.name} removed`))
                                    .catch((e: unknown) => showError(e, "Couldn't remove it.")),
                              },
                            ]}
                          />
                        </TableCell>
                      ) : null}
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </Panel>
        )}
      </Section>
      <ServiceDialog
        open={dialog.open}
        item={dialog.item}
        onOpenChange={(open) => setDialog((s) => ({ ...s, open }))}
      />
    </>
  );
}
