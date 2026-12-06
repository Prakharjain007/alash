"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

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
import { useMe } from "@/features/auth/me-context";
import { keys, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

type Cap = S["Capability"];
type Level = { label: string; caps: Cap[] };
type Area = { key: string; label: string; help: string; levels: Level[] };

/** Sections of the app and what each access level grants (the server's capabilities). */
export const ACCESS_AREAS: Area[] = [
  {
    key: "bookings",
    label: "Bookings and calendar",
    help: "Assigned only: just the functions they're working on.",
    levels: [
      { label: "Assigned only", caps: ["bookings.read_assigned"] },
      { label: "See all", caps: ["bookings.read_all"] },
      { label: "Edit", caps: ["bookings.read_all", "bookings.write"] },
    ],
  },
  {
    key: "clients",
    label: "Clients and enquiries",
    help: "Names, mobiles and notes of the families.",
    levels: [
      { label: "None", caps: [] },
      { label: "See", caps: ["clients.read"] },
      { label: "Edit", caps: ["clients.read", "clients.write"] },
    ],
  },
  {
    key: "crew",
    label: "Crew",
    help: "The freelancers you hire.",
    levels: [
      { label: "None", caps: [] },
      { label: "See", caps: ["crew.read"] },
      { label: "Edit", caps: ["crew.read", "crew.write"] },
    ],
  },
  {
    key: "photos",
    label: "Photos and galleries",
    help: "Upload: to functions they're assigned to. Manage: every gallery, sharing and Drive.",
    levels: [
      { label: "None", caps: [] },
      { label: "Upload", caps: ["media.upload"] },
      { label: "Manage", caps: ["media.upload", "media.manage"] },
    ],
  },
  {
    key: "money",
    label: "Money",
    help: "See: package prices, advances, balances and reports. Manage: quotations, invoices, payments, expenses.",
    levels: [
      { label: "None", caps: [] },
      { label: "See", caps: ["finance.read"] },
      { label: "Manage", caps: ["finance.read", "billing.manage"] },
    ],
  },
  {
    key: "settings",
    label: "Studio settings",
    help: "Profile, branding, packages, gallery defaults and message templates.",
    levels: [
      { label: "None", caps: [] },
      { label: "Edit", caps: ["studio.manage"] },
    ],
  },
  {
    key: "team",
    label: "Team",
    help: "Invite people, change roles and access.",
    levels: [
      { label: "None", caps: [] },
      { label: "Manage", caps: ["team.manage"] },
    ],
  },
];

/** The highest level of an area that a capability list fully covers. */
function levelOf(area: Area, caps: Set<string>): number {
  let found = 0;
  area.levels.forEach((l, i) => {
    if (l.caps.every((c) => caps.has(c))) found = i;
  });
  return found;
}

export function AccessDialog({
  member,
  onOpenChange,
}: {
  member: S["MemberOut"] | null;
  onOpenChange: (open: boolean) => void;
}) {
  return (
    <Dialog open={member !== null} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        {member ? <AccessBody member={member} onDone={() => onOpenChange(false)} /> : null}
      </DialogContent>
    </Dialog>
  );
}

function AccessBody({ member, onDone }: { member: S["MemberOut"]; onDone: () => void }) {
  const qc = useQueryClient();
  const me = useMe();
  const mine = new Set(me.active_studio?.capabilities ?? []);
  const start = new Set(member.capabilities ?? []);
  const [levels, setLevels] = useState<Record<string, number>>(() =>
    Object.fromEntries(ACCESS_AREAS.map((a) => [a.key, levelOf(a, start)])),
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const who = member.full_name ?? member.email ?? "this member";

  async function save(capabilities: Cap[] | null) {
    setBusy(true);
    setError(null);
    try {
      await call(
        api.PUT("/api/v1/team/members/{membership_id}/access", {
          params: { path: { membership_id: member.id } },
          body: { capabilities },
        }),
      );
      await qc.invalidateQueries({ queryKey: keys.members });
      toast.success(capabilities ? `Access saved for ${who}` : `${who} uses the role's access again`);
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save the access.");
    } finally {
      setBusy(false);
    }
  }

  const chosen = [...new Set(ACCESS_AREAS.flatMap((a) => a.levels[levels[a.key] ?? 0].caps))];
  return (
    <>
      <DialogHeader>
        <DialogTitle>Access for {who}</DialogTitle>
        <DialogDescription>
          Choose what they can see and change in each part of the studio. Changing their role later starts
          again from that role&apos;s access.
        </DialogDescription>
      </DialogHeader>
      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      <ul className="border-line divide-line max-h-[60vh] divide-y overflow-y-auto rounded-lg border">
        {ACCESS_AREAS.map((area) => (
          <li key={area.key} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
            <div className="min-w-0">
              <p className="text-ink text-sm font-medium">{area.label}</p>
              <p className="text-ink-soft text-caption">{area.help}</p>
            </div>
            <div
              role="radiogroup"
              aria-label={area.label}
              className="border-line-strong inline-flex rounded-lg border p-0.5"
            >
              {area.levels.map((level, i) => {
                const allowed = level.caps.every((c) => mine.has(c));
                const on = levels[area.key] === i;
                return (
                  <button
                    key={level.label}
                    type="button"
                    role="radio"
                    aria-checked={on}
                    disabled={!allowed}
                    title={allowed ? undefined : "You can only give access you have yourself"}
                    onClick={() => setLevels((prev) => ({ ...prev, [area.key]: i }))}
                    className={cn(
                      "rounded-md px-3 py-1.5 text-sm transition-colors disabled:cursor-not-allowed disabled:opacity-40",
                      on ? "bg-oxblood text-paper" : "text-ink hover:bg-surface-sunken",
                    )}
                  >
                    {level.label}
                  </button>
                );
              })}
            </div>
          </li>
        ))}
      </ul>
      <DialogFooter>
        {member.custom_access ? (
          <Button type="button" variant="ghost" disabled={busy} onClick={() => void save(null)}>
            Use the role&apos;s access
          </Button>
        ) : null}
        <Button type="button" variant="outline" onClick={onDone}>
          Cancel
        </Button>
        <Button type="button" disabled={busy} onClick={() => void save(chosen)}>
          {busy ? "Saving…" : "Save access"}
        </Button>
      </DialogFooter>
    </>
  );
}
