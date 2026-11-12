"use client";

import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { EmptyState } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useCrew, useRefreshBookings, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

import { ClashList } from "./parts";

/**
 * "Add crew" for one function: a multi-select list of the studio's active crew. People already
 * booked on another wedding that day are flagged before saving; saving still runs the server's
 * clash check and offers "Assign anyway", like the function form. Only crew changes here.
 */
function CrewPickerBody({
  orderId,
  fn,
  onOpenChange,
}: {
  orderId: string;
  fn: S["FunctionOut"];
  onOpenChange: (open: boolean) => void;
}) {
  const crew = useCrew(false);
  const refresh = useRefreshBookings();
  const [selected, setSelected] = useState<Set<string>>(() => new Set(fn.crew.map((c) => c.id)));
  const [query, setQuery] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [clashes, setClashes] = useState<S["Clash"][] | null>(null);

  const people = crew.data ?? [];
  // Who is already on another booking that day (checked once for every active crew member).
  const busy = useQuery({
    queryKey: ["crew-busy", orderId, fn.id, fn.event_date, people.map((p) => p.id).join(",")],
    enabled: people.length > 0 && Boolean(fn.event_date),
    queryFn: () =>
      call(
        api.POST("/api/v1/bookings/availability", {
          body: {
            exclude_order_id: orderId,
            functions: [
              {
                function_id: fn.id,
                event_date: fn.event_date,
                date_tentative: fn.date_tentative,
                crew_ids: people.map((p) => p.id),
              },
            ],
          },
        }),
      ),
  });
  const busyWith = new Map<string, string>();
  for (const c of busy.data?.clashes ?? []) {
    if (c.type === "crew" && c.crew_member_id && !busyWith.has(c.crew_member_id))
      busyWith.set(c.crew_member_id, `${c.other_function_name}: ${c.other_order_title}`);
  }

  const q = query.trim().toLowerCase();
  const shown = q
    ? people.filter((p) => p.name.toLowerCase().includes(q) || p.role.toLowerCase().includes(q))
    : people;
  const cost = people
    .filter((p) => selected.has(p.id))
    .reduce((sum, p) => sum + (p.daily_rate_paise ?? 0), 0);
  const ratesVisible = people.some((p) => p.daily_rate_paise !== null);

  function toggle(id: string, on: boolean) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (on) next.add(id);
      else next.delete(id);
      return next;
    });
    setClashes(null);
  }

  async function save(acknowledge: boolean) {
    setSaving(true);
    setError(null);
    try {
      const booking = await call(
        api.PATCH("/api/v1/bookings/{order_id}/functions/{function_id}", {
          params: { path: { order_id: orderId, function_id: fn.id } },
          body: { crew_ids: [...selected], acknowledge_clashes: acknowledge },
        }),
      );
      refresh(booking);
      toast.success(`Crew updated for ${fn.name}`);
      onOpenChange(false);
    } catch (e) {
      if (e instanceof ApiError && e.code === "booking_clash") setClashes(e.clashes());
      else setError(e instanceof ApiError ? e.message : "Couldn't update the crew.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <DialogHeader>
        <DialogTitle>Add crew to {fn.name}</DialogTitle>
        <DialogDescription>
          {fn.event_date ? formatDate(fn.event_date) : "Date to be decided"}
          {fn.venue ? `, ${fn.venue}` : ""}. Tick everyone who is shooting this function.
        </DialogDescription>
      </DialogHeader>

      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {crew.isPending ? <p className="text-ink-soft text-sm">Loading your crew…</p> : null}
      {crew.data && people.length === 0 ? (
        <EmptyState
          title="No crew yet"
          body="Add the freelancers you hire (second shooters, drone, video) once, then pick them for any function."
          action={
            <Link href="/crew" className={buttonVariants({ variant: "outline" })}>
              Go to Crew
            </Link>
          }
        />
      ) : null}

      {people.length > 0 ? (
        <div className="space-y-3">
          {people.length > 6 ? (
            <div className="relative">
              <Search
                className="text-ink-muted absolute top-1/2 left-3 size-4 -translate-y-1/2"
                aria-hidden
              />
              <Input
                aria-label="Search crew"
                placeholder="Search by name or role"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="pl-9"
              />
            </div>
          ) : null}
          <ul
            aria-label="Crew"
            className="border-line divide-line max-h-80 divide-y overflow-y-auto rounded-xl border"
          >
            {shown.map((p) => {
              const checked = selected.has(p.id);
              const elsewhere = busyWith.get(p.id);
              const id = `crew-pick-${p.id}`;
              return (
                <li key={p.id}>
                  <label
                    htmlFor={id}
                    className={cn(
                      "flex cursor-pointer items-start gap-3 px-4 py-3 transition-colors",
                      checked ? "bg-champagne-subtle" : "hover:bg-paper",
                    )}
                  >
                    <Checkbox
                      id={id}
                      checked={checked}
                      onCheckedChange={(v) => toggle(p.id, v === true)}
                      className="mt-0.5"
                    />
                    <span className="min-w-0 flex-1">
                      <span className="text-ink block text-sm font-medium">{p.name}</span>
                      <span className="text-ink-soft block text-sm">{p.role}</span>
                      {elsewhere ? (
                        <Badge variant="warning" className="mt-1 h-auto whitespace-normal">
                          Booked elsewhere: {elsewhere}
                        </Badge>
                      ) : null}
                    </span>
                    {p.daily_rate_paise !== null ? (
                      <span className="text-ink-soft shrink-0 text-sm tabular-nums">
                        {formatPaise(p.daily_rate_paise)}/day
                      </span>
                    ) : null}
                  </label>
                </li>
              );
            })}
            {shown.length === 0 ? (
              <li className="text-ink-soft px-4 py-3 text-sm">No crew match “{query}”.</li>
            ) : null}
          </ul>
          <p className="text-ink-soft text-sm" aria-live="polite">
            {selected.size === 0
              ? "Nobody selected."
              : `${selected.size} selected${ratesVisible ? `, about ${formatPaise(cost)} for the day` : ""}.`}
          </p>
        </div>
      ) : null}

      {clashes ? <ClashList clashes={clashes} /> : null}

      <DialogFooter>
        <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
          Cancel
        </Button>
        {clashes ? (
          <Button type="button" disabled={saving} onClick={() => save(true)}>
            {saving ? "Saving…" : "Assign anyway"}
          </Button>
        ) : (
          <Button type="button" disabled={saving || people.length === 0} onClick={() => save(false)}>
            {saving ? "Saving…" : "Save crew"}
          </Button>
        )}
      </DialogFooter>
    </>
  );
}

export function CrewPickerDialog({
  open,
  onOpenChange,
  orderId,
  fn,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  orderId: string;
  fn: S["FunctionOut"] | null;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-lg">
        {open && fn ? <CrewPickerBody orderId={orderId} fn={fn} onOpenChange={onOpenChange} /> : null}
      </DialogContent>
    </Dialog>
  );
}
