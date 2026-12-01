"use client";

import {
  ArrowRight,
  CalendarPlus,
  Check,
  HardDrive,
  ImagePlus,
  Plus,
  UserPlus,
  UsersRound,
  X,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { useState, useSyncExternalStore } from "react";

import { Panel } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { useCan, useMe } from "@/features/auth/me-context";
import { useDriveStatus } from "@/features/media/api";
import { useBookings, useCrew, useMembers, useStudio } from "@/features/studio-data";
import { cn } from "@/lib/utils";

type Step = {
  key: string;
  icon: LucideIcon;
  title: string;
  body: string;
  href: string;
  cta: string;
  done: boolean;
  /** Parts of the step, each ticked off on its own (shown while the step is open). */
  parts?: { label: string; href: string; done: boolean }[];
};

const hiddenKey = (studioId: string) => `slate:get-started-hidden:${studioId}`;
const HIDE_EVENT = "slate:get-started-hidden";

function readHidden(studioId: string): boolean {
  try {
    return localStorage.getItem(hiddenKey(studioId)) === "1";
  } catch {
    return false;
  }
}

function subscribe(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(HIDE_EVENT, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(HIDE_EVENT, onChange);
  };
}

/**
 * "Get your studio ready": the first things a new studio does, ticked off from data the app already
 * has. Owners only. It disappears once every step is done, or when the owner hides it (remembered
 * in this browser). The letterhead isn't here: the banner above every page already asks for it.
 */
export function GetStarted() {
  const can = useCan();
  const me = useMe();
  const studioId = me.active_studio?.id ?? "";
  const show = can("studio.manage");
  const [dismissed, setDismissed] = useState(false);
  const hidden = useSyncExternalStore(
    subscribe,
    () => readHidden(studioId),
    () => true, // hidden on the server, so it never flashes before storage is read
  );

  const studio = useStudio();
  const crew = useCrew(false, show && can("crew.read"));
  const bookings = useBookings({ q: "", offset: 0 });
  const drive = useDriveStatus(show);
  const members = useMembers();

  if (!show || hidden || dismissed) return null;
  if (!studio.data || !bookings.data || !drive.data || !members.data) return null;
  if (can("crew.read") && !crew.data) return null;

  // A one-person studio (solo mode) isn't asked to add crew or invite a team.
  const solo = studio.data.solo_mode;
  const steps: Step[] = [
    {
      key: "booking",
      icon: CalendarPlus,
      title: "Make your first booking",
      body: "Add the couple, their functions and the quotation.",
      href: "/bookings/new",
      cta: "New booking",
      done: bookings.data.total > 0,
    },
    ...(can("crew.write") && !solo
      ? [
          {
            key: "crew",
            icon: UsersRound,
            title: "Add your crew",
            body: "Photographers and videographers you hire, with their daily rates.",
            href: "/crew",
            cta: "Add crew",
            done: (crew.data?.length ?? 0) > 0,
          },
        ]
      : []),
    ...(drive.data.configured
      ? [
          {
            key: "drive",
            icon: HardDrive,
            title: "Connect Google Drive",
            body: "Originals are kept in your own Drive, in a folder per wedding.",
            href: "/settings/drive",
            cta: "Connect Drive",
            done: drive.data.connected,
          },
        ]
      : []),
    (() => {
      const parts = [
        { label: "Logo", href: "/settings/studio", done: Boolean(studio.data.logo_url) },
        {
          label: "Contact number",
          href: "/settings/studio",
          done: Boolean(studio.data.phone || studio.data.whatsapp),
        },
        { label: "Studio address", href: "/settings/studio", done: Boolean(studio.data.address) },
        ...(can("billing.manage")
          ? [
              {
                label:
                  me.active_studio?.country === "IN"
                    ? "UPI or bank for payments"
                    : "Bank details for payments",
                href: "/settings/billing",
                done: Boolean(me.active_studio?.payments_ready),
              },
            ]
          : []),
      ];
      const missing = parts.find((p) => !p.done);
      return {
        key: "details",
        icon: ImagePlus,
        title: "Complete your studio details",
        body: "Quotations, invoices and galleries show these to your clients.",
        href: missing?.href ?? "/settings/studio",
        cta: "Add details",
        done: !missing,
        parts,
      };
    })(),
    ...(can("team.manage") && !solo
      ? [
          {
            key: "team",
            icon: UserPlus,
            title: "Invite your team",
            body: "Managers, photographers and editors get their own sign-in.",
            href: "/team",
            cta: "Invite",
            done: members.data.length > 1,
          },
        ]
      : []),
  ];
  const done = steps.filter((s) => s.done).length;
  if (done === steps.length) return null;

  function hide() {
    setDismissed(true); // covers private mode, where storage may throw
    try {
      localStorage.setItem(hiddenKey(studioId), "1");
      window.dispatchEvent(new Event(HIDE_EVENT));
    } catch {
      // Stays hidden for this visit only.
    }
  }

  return (
    <section aria-labelledby="get-started-title">
      <Panel flush>
        <div className="flex items-start justify-between gap-4 px-5 pt-5 sm:px-6">
          <div className="min-w-0 space-y-1">
            <h2 id="get-started-title" className="text-ink text-section font-semibold">
              Get your studio ready
            </h2>
            <p className="text-ink-soft text-sm">
              {done} of {steps.length} done. Each step takes a minute or two.
            </p>
          </div>
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={hide}
            aria-label="Hide this checklist"
            className="text-ink-muted -mt-1 -mr-2 shrink-0"
          >
            <X aria-hidden />
          </Button>
        </div>
        <div className="bg-line mx-5 mt-4 h-1 overflow-hidden rounded-full sm:mx-6" aria-hidden>
          <div
            className="bg-oxblood h-full rounded-full"
            style={{ width: `${(done / steps.length) * 100}%` }}
          />
        </div>
        <ol className="divide-line border-line mt-4 divide-y border-t">
          {steps.map((s) => (
            <li
              key={s.key}
              className={cn(
                "flex items-center gap-4 px-5 py-3.5 sm:px-6",
                !s.done && "hover:bg-paper relative",
              )}
            >
              <span
                aria-hidden
                className={cn(
                  "flex size-9 shrink-0 items-center justify-center rounded-full",
                  s.done ? "bg-success-subtle text-success" : "bg-champagne-subtle text-burgundy",
                )}
              >
                {s.done ? <Check className="size-4.5" /> : <s.icon className="size-4.5" />}
              </span>
              <div className="min-w-0 flex-1">
                <p className={cn("text-sm font-medium", s.done ? "text-ink-muted line-through" : "text-ink")}>
                  {s.done ? <span className="sr-only">Done: </span> : null}
                  {s.title}
                </p>
                {s.done ? null : <p className="text-ink-soft text-caption mt-0.5">{s.body}</p>}
                {!s.done && s.parts ? (
                  <ul className="relative z-10 mt-2 flex flex-wrap gap-1.5" aria-label={`${s.title}: parts`}>
                    {s.parts.map((p) => (
                      <li key={p.label}>
                        {p.done ? (
                          <span className="bg-success-subtle text-success text-caption inline-flex items-center gap-1 rounded-full px-2.5 py-1">
                            <Check className="size-3" aria-hidden />
                            <span className="sr-only">Done: </span>
                            {p.label}
                          </span>
                        ) : (
                          <Link
                            href={p.href}
                            className="border-line-strong bg-surface text-ink text-caption hover:border-oxblood focus-visible:ring-burgundy inline-flex items-center gap-1 rounded-full border px-2.5 py-1 outline-none focus-visible:ring-2"
                          >
                            <Plus className="text-burgundy size-3" aria-hidden />
                            {p.label}
                          </Link>
                        )}
                      </li>
                    ))}
                  </ul>
                ) : null}
              </div>
              {s.done ? null : (
                <Link
                  href={s.href}
                  className="text-burgundy inline-flex shrink-0 items-center gap-1 text-sm font-medium underline-offset-4 after:absolute after:inset-0 hover:underline"
                >
                  <span className="hidden sm:inline">{s.cta}</span>
                  <span className="sr-only sm:hidden">{s.cta}</span>
                  <ArrowRight className="size-4" aria-hidden />
                </Link>
              )}
            </li>
          ))}
        </ol>
      </Panel>
    </section>
  );
}
