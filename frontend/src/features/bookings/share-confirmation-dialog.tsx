"use client";

import { Copy } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button, buttonVariants } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useMe } from "@/features/auth/me-context";
import { useStudio, type S } from "@/features/studio-data";
import { formatDate, formatPaise, formatTime, whatsappLink } from "@/lib/format";
import { fillTemplate, firstName, templateFor } from "@/lib/message-templates";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

const JUST_SAVED_KEY = "studio-slate:share-booking";

/** Marks a booking as just saved, so its page offers to share it once (not on later visits). */
export function rememberJustSaved(bookingId: string) {
  try {
    sessionStorage.setItem(JUST_SAVED_KEY, bookingId);
  } catch {
    // Storage blocked: the page just doesn't show the offer; Share booking is still there.
  }
}

/** True once for a booking that was just saved; reading it clears the mark. */
export function takeJustSaved(bookingId: string): boolean {
  try {
    if (sessionStorage.getItem(JUST_SAVED_KEY) !== bookingId) return false;
    sessionStorage.removeItem(JUST_SAVED_KEY);
    return true;
  } catch {
    return false;
  }
}

function when(fn: S["FunctionOut"]): string {
  const day = fn.event_date
    ? formatDate(fn.event_date) + (fn.date_tentative ? " (tentative)" : "")
    : "date to be decided";
  const time = formatTime(fn.start_time);
  return time ? `${day}, ${time}` : day;
}

function money(paise: number | null | undefined, showZero = false): string | null {
  if (paise === null || paise === undefined) return null;
  return paise > 0 || showZero ? formatPaise(paise) : null;
}

function bookingVars(booking: S["OrderOut"], studio: string) {
  const first = booking.functions.find((f) => f.event_date) ?? booking.functions[0];
  const priced = booking.total_amount_paise !== null;
  return {
    studio,
    booking: booking.title,
    date: first?.event_date ? formatDate(first.event_date) : null,
    venue: first?.venue ?? null,
    total: priced ? money(booking.total_amount_paise, true) : null,
    received: priced ? money(booking.paid_paise) : null,
    balance: priced ? money(booking.balance_paise) : null,
  };
}

function clientMessage(booking: S["OrderOut"], studio: string, template: string): string {
  return fillTemplate(template, {
    ...bookingVars(booking, studio),
    name: firstName(booking.client.full_name),
    functions: booking.functions
      .map((f) => `- ${f.name}: ${when(f)}${f.venue ? `, ${f.venue}` : ""}`)
      .join("\n"),
  });
}

function crewMessage(booking: S["OrderOut"], crewId: string, name: string, studio: string, template: string) {
  const mine = booking.functions.filter((f) => f.crew.some((c) => c.id === crewId));
  const poc = booking.contacts[0];
  return fillTemplate(template, {
    ...bookingVars(booking, studio),
    total: null,
    received: null,
    balance: null,
    name: firstName(name),
    functions: mine
      .map(
        (f) => `- ${f.name}: ${when(f)}${f.venue ? `, ${f.venue}` : ""}${f.map_url ? ` (${f.map_url})` : ""}`,
      )
      .join("\n"),
    contact: poc ? `${poc.name}${poc.relation ? ` (${poc.relation})` : ""}, ${poc.phone}` : null,
  });
}

type Recipient = { key: string; name: string; who: string; phone: string; message: string };

function RecipientRow({ r, onChange }: { r: Recipient; onChange: (message: string) => void }) {
  const id = `share-${r.key}`;
  return (
    <li className="border-line space-y-2 border-b pb-4 last:border-b-0 last:pb-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Label htmlFor={id} className="text-ink text-sm font-medium">
          {r.name} <span className="text-ink-soft font-normal">{r.who}</span>
        </Label>
        <div className="flex gap-2">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() =>
              navigator.clipboard
                .writeText(r.message)
                .then(() => toast.success("Message copied"))
                .catch(() => toast.error("Couldn't copy. Select the text instead."))
            }
            aria-label={`Copy the message for ${r.name}`}
          >
            <Copy data-icon="inline-start" aria-hidden /> Copy
          </Button>
          <a
            href={whatsappLink(r.phone, r.message)}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={`Send to ${r.name} on WhatsApp`}
            className={buttonVariants({ variant: "outline", size: "sm" })}
          >
            <WhatsAppIcon data-icon="inline-start" aria-hidden /> WhatsApp
          </a>
        </div>
      </div>
      <Textarea id={id} rows={4} value={r.message} onChange={(e) => onChange(e.target.value)} />
    </li>
  );
}

/**
 * After a booking is saved: ready-to-send WhatsApp messages for the family and each crew member.
 * Each opens WhatsApp from the studio's own phone, so nothing is sent until the studio taps Send there.
 */
export function ShareConfirmationDialog({
  booking,
  open,
  onOpenChange,
}: {
  booking: S["OrderOut"];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const me = useMe();
  const studio = me.active_studio?.name ?? "our studio";
  const saved = useStudio().data?.message_templates;
  const familyTemplate = templateFor(saved, "booking_family");
  const crewTemplate = templateFor(saved, "booking_crew");
  const crew = new Map<string, { name: string; phone: string | null; role: string }>();
  for (const f of booking.functions) for (const c of f.crew) crew.set(c.id, c);
  const familyPhone = booking.couple_phone ?? booking.client.phone;
  const initial: Recipient[] = [
    ...(familyPhone
      ? [
          {
            key: "family",
            name: booking.client.full_name,
            who: "family",
            phone: familyPhone,
            message: clientMessage(booking, studio, familyTemplate),
          },
        ]
      : []),
    ...[...crew.entries()]
      .filter(([, c]) => c.phone)
      .map(([id, c]) => ({
        key: id,
        name: c.name,
        who: c.role,
        phone: c.phone as string,
        message: crewMessage(booking, id, c.name, studio, crewTemplate),
      })),
  ];
  const [edited, setEdited] = useState<Record<string, string>>({});
  const recipients = initial.map((r) => ({ ...r, message: edited[r.key] ?? r.message }));
  const noPhone = [...crew.values()].filter((c) => !c.phone).map((c) => c.name);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Share the booking</DialogTitle>
          <DialogDescription>
            Ready messages for the family and the crew. Edit them if you like; WhatsApp opens on your phone or
            computer, and nothing is sent until you tap Send there.
          </DialogDescription>
        </DialogHeader>
        {recipients.length === 0 ? (
          <p className="text-ink-soft text-sm">
            No one has a mobile number yet. Add the family&apos;s or the crew&apos;s mobile to send them the
            details.
          </p>
        ) : (
          <ul className="max-h-[60vh] space-y-4 overflow-y-auto pr-1">
            {recipients.map((r) => (
              <RecipientRow
                key={r.key}
                r={r}
                onChange={(message) => setEdited((prev) => ({ ...prev, [r.key]: message }))}
              />
            ))}
          </ul>
        )}
        {noPhone.length > 0 ? (
          <p className="text-ink-muted text-caption">No mobile saved for {noPhone.join(", ")}.</p>
        ) : null}
        <DialogFooter>
          <Button type="button" onClick={() => onOpenChange(false)}>
            Done
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
