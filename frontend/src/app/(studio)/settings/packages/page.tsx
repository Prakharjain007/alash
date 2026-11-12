"use client";

import { Package } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { RowActions } from "@/components/shared/row-actions";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import { usePackages, useRemovePackage } from "@/features/packages/api";
import { PackageDialog } from "@/features/packages/package-dialog";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { formatPaise } from "@/lib/format";

const summary = (p: S["PackageOut"]) =>
  [
    p.services.length ? p.services.map((s) => `${s.count ?? 1} ${s.name}`).join(", ") : null,
    p.deliverables.length ? `${p.deliverables.length} deliverables` : null,
    p.complimentary.length ? `${p.complimentary.length} complimentary` : null,
    p.add_ons.length ? `${p.add_ons.length} add-ons` : null,
  ]
    .filter(Boolean)
    .join(", ");

export default function PackagesSettingsPage() {
  const can = useCan();
  const packages = usePackages();
  const remove = useRemovePackage();
  const [dialog, setDialog] = useState<{ open: boolean; pkg?: S["PackageOut"] }>({ open: false });
  const manage = can("studio.manage");

  async function removeOne(p: S["PackageOut"]) {
    try {
      await remove.mutateAsync(p.id);
      toast.success(`${p.name} removed. Bookings that used it keep its name.`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't remove the package.");
    }
  }

  return (
    <>
      <PageHeader
        title="Packages"
        description="The packages you sell. Pick one on a booking to fill its package and total; its quotation starts with what the package includes."
      />
      <Section
        icon={Package}
        id="packages"
        title="Your packages"
        actions={manage ? <Button onClick={() => setDialog({ open: true })}>Add package</Button> : null}
      >
        {packages.isPending ? <RowsSkeleton rows={2} /> : null}
        {packages.isError ? <ErrorState error={packages.error} onRetry={() => packages.refetch()} /> : null}
        {!packages.data ? null : packages.data.length === 0 ? (
          <EmptyState
            title="No packages yet"
            body="Add the packages you offer, like Silver, Gold or Platinum, with their price and what they include."
            action={
              manage ? <Button onClick={() => setDialog({ open: true })}>Add package</Button> : undefined
            }
          />
        ) : (
          <Panel flush>
            <ul className="divide-line divide-y">
              {packages.data.map((p) => (
                <li key={p.id} className="flex flex-wrap items-start justify-between gap-3 px-5 py-4 sm:px-6">
                  <div className="min-w-0 space-y-0.5">
                    <p className="text-ink flex flex-wrap items-baseline gap-x-3 gap-y-1">
                      <span className="font-display text-xl font-semibold">{p.name}</span>
                      {p.price_paise !== null ? (
                        <span className="text-ink-soft text-sm tabular-nums">
                          {formatPaise(p.price_paise)}
                        </span>
                      ) : null}
                    </p>
                    {p.description ? <p className="text-ink-soft text-sm">{p.description}</p> : null}
                    <p className="text-ink-muted text-caption">{summary(p) || "Nothing listed yet"}</p>
                  </div>
                  {manage ? (
                    <div className="flex items-center gap-1">
                      <Button
                        variant="outline"
                        size="sm"
                        aria-label={`Edit ${p.name}`}
                        onClick={() => setDialog({ open: true, pkg: p })}
                      >
                        Edit
                      </Button>
                      <RowActions
                        label={`Actions for ${p.name}`}
                        actions={[{ label: "Remove", destructive: true, onSelect: () => void removeOne(p) }]}
                      />
                    </div>
                  ) : null}
                </li>
              ))}
            </ul>
          </Panel>
        )}
      </Section>
      <PackageDialog
        open={dialog.open}
        pkg={dialog.pkg}
        onOpenChange={(open) => setDialog((s) => ({ ...s, open }))}
      />
    </>
  );
}
