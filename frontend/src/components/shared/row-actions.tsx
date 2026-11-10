"use client";

import { MoreHorizontal } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export type RowAction = {
  label: string;
  onSelect: () => void;
  destructive?: boolean;
  disabled?: boolean;
  hidden?: boolean;
};

/**
 * The "…" menu at the end of a table row. Keeps rows calm: one primary click target (the row
 * link), secondary actions here. `label` names the row for screen readers ("Actions for Aman Joshi").
 */
export function RowActions({ label, actions }: { label: string; actions: RowAction[] }) {
  const visible = actions.filter((a) => !a.hidden);
  if (visible.length === 0) return null;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={<Button variant="ghost" size="icon-sm" aria-label={label} className="text-ink-soft" />}
      >
        <MoreHorizontal />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-auto min-w-44">
        {visible.map((a) => (
          <DropdownMenuItem
            key={a.label}
            variant={a.destructive ? "destructive" : "default"}
            disabled={a.disabled}
            onClick={a.onSelect}
          >
            {a.label}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
