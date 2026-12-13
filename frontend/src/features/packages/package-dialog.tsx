"use client";

import { Plus, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ChoiceSelect } from "@/components/shared/choice-select";
import { Field } from "@/components/shared/form-layout";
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
import { Textarea } from "@/components/ui/textarea";
import { CountedList, key, type Counted } from "@/features/billing/quote-editor";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { QUOTE_ADD_ONS, QUOTE_DELIVERABLES, QUOTE_SERVICES } from "@/lib/choices";
import { paiseToRupeesInput, rupeesToPaise } from "@/lib/format";
import { useRegion } from "@/lib/region";

import { useSavePackage } from "./api";

type AddOnRow = { key: number; name: string; price: string; unit: string };

const counted = (rows: { count?: number; name: string }[] | undefined): Counted[] =>
  (rows ?? []).map((r) => ({ key: key(), count: r.count ?? 1, name: r.name }));
const clean = (rows: Counted[]) =>
  rows.filter((r) => r.name.trim()).map((r) => ({ count: r.count, name: r.name.trim() }));

/**
 * Add or edit a premade package: its price, a line about it, what's included at every function,
 * deliverables, complimentary items and optional add-ons. Bookings pick it by name.
 */
export function PackageDialog({
  open,
  onOpenChange,
  pkg,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  pkg?: S["PackageOut"];
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-3xl">
        {open ? <PackageForm pkg={pkg} onDone={() => onOpenChange(false)} /> : null}
      </DialogContent>
    </Dialog>
  );
}

function PackageForm({ pkg, onDone }: { pkg?: S["PackageOut"]; onDone: () => void }) {
  const { symbol } = useRegion();
  const save = useSavePackage();
  const [name, setName] = useState(pkg?.name ?? "");
  const [price, setPrice] = useState(pkg?.price_paise ? paiseToRupeesInput(pkg.price_paise) : "");
  const [description, setDescription] = useState(pkg?.description ?? "");
  const [services, setServices] = useState<Counted[]>(() => counted(pkg?.services));
  const [deliverables, setDeliverables] = useState<Counted[]>(() => counted(pkg?.deliverables));
  const [complimentary, setComplimentary] = useState<Counted[]>(() => counted(pkg?.complimentary));
  const [addOns, setAddOns] = useState<AddOnRow[]>(() =>
    (pkg?.add_ons ?? []).map((a) => ({
      key: key(),
      name: a.name,
      price: a.price_paise ? paiseToRupeesInput(a.price_paise) : "",
      unit: a.unit ?? "",
    })),
  );
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!name.trim()) return setError("Name the package, e.g. Gold.");
    const pricePaise = price.trim() ? rupeesToPaise(price) : 0;
    if (pricePaise === null) return setError("Enter the price in rupees, e.g. 225000.");
    const badAddOn = addOns.find((a) => a.price.trim() && rupeesToPaise(a.price) === null);
    if (badAddOn) return setError(`Enter the price of ${badAddOn.name || "the add-on"} in rupees.`);
    try {
      await save.mutateAsync({
        id: pkg?.id,
        body: {
          name: name.trim(),
          price_paise: pricePaise,
          description: description.trim() || null,
          services: clean(services),
          deliverables: clean(deliverables),
          complimentary: clean(complimentary),
          add_ons: addOns
            .filter((a) => a.name.trim())
            .map((a) => ({
              name: a.name.trim(),
              price_paise: rupeesToPaise(a.price) ?? 0,
              unit: a.unit.trim() || null,
              quantity: 1,
              included: false,
            })),
        },
      });
      toast.success(pkg ? "Package saved" : "Package added");
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't save the package.");
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      <DialogHeader>
        <DialogTitle>{pkg ? `Edit ${pkg.name}` : "Add a package"}</DialogTitle>
        <DialogDescription>
          Pick it on a booking to fill the package and total. The booking&apos;s quotation starts with
          everything listed here, and you can still change it there.
        </DialogDescription>
      </DialogHeader>
      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_12rem]">
        <Field label="Package name" required htmlFor="pk-name">
          <Input
            id="pk-name"
            placeholder="e.g. Gold"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </Field>
        <Field label={`Price (${symbol})`} htmlFor="pk-price" hint="For the whole event.">
          <Input
            id="pk-price"
            inputMode="decimal"
            placeholder="e.g. 225000"
            value={price}
            onChange={(e) => setPrice(e.target.value)}
          />
        </Field>
      </div>
      <Field
        label="About this package"
        htmlFor="pk-about"
        hint="Optional. Printed at the top of the quotation."
      >
        <Textarea
          id="pk-about"
          rows={2}
          placeholder="e.g. Two-day wedding coverage with a candid and a cinematic team"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </Field>
      <fieldset className="space-y-2">
        <legend className="text-subsection text-ink font-semibold">Included at every function</legend>
        <CountedList
          rows={services}
          onChange={setServices}
          listLabel="Included at every function"
          itemLabel="Included item"
          noun="team member or service"
          addLabel="Add to every function"
          options={QUOTE_SERVICES}
        />
      </fieldset>
      <fieldset className="space-y-2">
        <legend className="text-subsection text-ink font-semibold">Deliverables</legend>
        <CountedList
          rows={deliverables}
          onChange={setDeliverables}
          listLabel="Package deliverables"
          itemLabel="Package deliverable"
          noun="deliverable"
          addLabel="Add deliverable"
          options={QUOTE_DELIVERABLES}
        />
      </fieldset>
      <fieldset className="space-y-2">
        <legend className="text-subsection text-ink font-semibold">Complimentary</legend>
        <CountedList
          rows={complimentary}
          onChange={setComplimentary}
          listLabel="Package complimentary items"
          itemLabel="Package complimentary item"
          noun="complimentary item"
          addLabel="Add complimentary item"
          options={QUOTE_DELIVERABLES}
        />
      </fieldset>
      <fieldset className="space-y-2">
        <legend className="text-subsection text-ink font-semibold">Add-ons offered</legend>
        <p className="text-ink-soft text-sm">Listed as optional on the quotation, each with its own price.</p>
        <ul className="space-y-2" aria-label="Package add-ons">
          {addOns.map((a, i) => {
            const patch = (p: Partial<AddOnRow>) =>
              setAddOns((rows) => rows.map((x) => (x.key === a.key ? { ...x, ...p } : x)));
            const label = a.name || "Add-on";
            return (
              <li
                key={a.key}
                className="border-line grid gap-2 rounded-lg border p-2 sm:grid-cols-[minmax(0,1fr)_8rem_8rem_auto]"
              >
                <div className="min-w-0">
                  <label htmlFor={`pk-ao${a.key}`} className="sr-only">
                    Package add-on {i + 1}
                  </label>
                  <ChoiceSelect
                    id={`pk-ao${a.key}`}
                    value={a.name}
                    onChange={(next) => patch({ name: next })}
                    options={QUOTE_ADD_ONS}
                    placeholder="Choose an add-on"
                    otherLabel="Something else…"
                    otherPlaceholder="e.g. Haldi highlights reel"
                  />
                </div>
                <Input
                  aria-label={`${label} price in rupees`}
                  inputMode="decimal"
                  placeholder="e.g. 8000"
                  value={a.price}
                  onChange={(e) => patch({ price: e.target.value })}
                />
                <Input
                  aria-label={`${label} per`}
                  placeholder="e.g. per sheet"
                  value={a.unit}
                  onChange={(e) => patch({ unit: e.target.value })}
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={`Remove ${label}`}
                  onClick={() => setAddOns((rows) => rows.filter((x) => x.key !== a.key))}
                >
                  <X className="size-4" aria-hidden />
                </Button>
              </li>
            );
          })}
        </ul>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => setAddOns((rows) => [...rows, { key: key(), name: "", price: "", unit: "" }])}
        >
          <Plus className="size-4" aria-hidden /> Add add-on
        </Button>
      </fieldset>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          Cancel
        </Button>
        <Button type="submit" state={save.status} disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save package"}
        </Button>
      </DialogFooter>
    </form>
  );
}
