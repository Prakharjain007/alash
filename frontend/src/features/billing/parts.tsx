"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { S } from "@/features/studio-data";
import { cn } from "@/lib/utils";

import { PAYMENT_STATE_LABELS } from "./api";

const STATE_VARIANT = {
  paid: "success",
  partial: "warning",
  unpaid: "danger",
  credited: "neutral",
  cancelled: "neutral",
} as const;

export function PaymentStateBadge({ state }: { state: S["InvoiceSummary"]["payment_state"] }) {
  return (
    <Badge variant={STATE_VARIANT[state]} className={cn(state === "cancelled" && "line-through")}>
      {PAYMENT_STATE_LABELS[state]}
    </Badge>
  );
}

/** Right-aligned figures that line up digit for digit. */
export const TABLE_FIGURE = "text-right tabular-nums";

/** Indian financial year: 1 April to 31 March. */
export function financialYear(today: Date) {
  const startYear = today.getMonth() >= 3 ? today.getFullYear() : today.getFullYear() - 1;
  return {
    start: `${startYear}-04-01`,
    end: `${startYear + 1}-03-31`,
    label: `FY ${startYear}-${String(startYear + 1).slice(2)}`,
  };
}

/** Previous / next buttons under a paged table. */
export function Pager({
  offset,
  pageSize,
  total,
  onChange,
}: {
  offset: number;
  pageSize: number;
  total: number;
  onChange: (offset: number) => void;
}) {
  if (total <= pageSize) return null;
  return (
    <nav aria-label="Pages" className="text-ink-soft flex items-center justify-between gap-2 text-sm">
      <span className="tabular-nums">
        {offset + 1} to {Math.min(offset + pageSize, total)} of {total}
      </span>
      <span className="flex gap-2">
        <PagerButton disabled={offset === 0} onClick={() => onChange(offset - pageSize)}>
          Previous
        </PagerButton>
        <PagerButton disabled={offset + pageSize >= total} onClick={() => onChange(offset + pageSize)}>
          Next
        </PagerButton>
      </span>
    </nav>
  );
}

function PagerButton(props: { disabled: boolean; onClick: () => void; children: string }) {
  return (
    <Button variant="outline" size="sm" disabled={props.disabled} onClick={props.onClick}>
      {props.children}
    </Button>
  );
}
