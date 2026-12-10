"use client";

import { CalendarClock, MessageCircle } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { DatePicker } from "@/components/shared/date-picker";
import { Field } from "@/components/shared/form-layout";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { formatDate, toIsoDate } from "@/lib/format";

import { useExtendQuotation, useQuoteExpiryReminder } from "./api";

/** Days from today to an ISO date (negative once it has passed). */
export function daysUntil(iso: string, today: Date = new Date()): number {
  const [y, m, d] = iso.split("-").map(Number);
  const end = Date.UTC(y, m - 1, d);
  const now = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  return Math.round((end - now) / 86_400_000);
}

/** What to tell the studio about a sent quotation's validity; null when there's nothing to say. */
export function validityNotice(
  q: Pick<S["QuotationOut"], "valid_until" | "expired" | "accepted_version" | "client_accepted_version">,
  sent: boolean,
  today: Date = new Date(),
): { tone: "danger" | "warning"; text: string } | null {
  if (!sent || !q.valid_until || q.accepted_version || q.client_accepted_version) return null;
  if (q.expired) {
    return {
      tone: "danger",
      text: `Expired on ${formatDate(q.valid_until)}. The family can't accept it until you extend the date.`,
    };
  }
  const days = daysUntil(q.valid_until, today);
  if (days < 0 || days > 2) return null;
  const when = days === 0 ? "today" : days === 1 ? "tomorrow" : `on ${formatDate(q.valid_until)}`;
  return { tone: "warning", text: `Expires ${when} and the family hasn't accepted it yet.` };
}

/** Moves the sent quotation's last day for accepting. */
export function ExtendDialog({
  q,
  open,
  onOpenChange,
}: {
  q: S["QuotationOut"];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const extend = useExtendQuotation(q.id);
  const suggested = new Date();
  suggested.setDate(suggested.getDate() + 14);
  const [value, setValue] = useState<string>(toIsoDate(suggested));
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Extend the quotation</DialogTitle>
          <DialogDescription>
            {q.valid_until
              ? `It is valid until ${formatDate(q.valid_until)}. The family's link and PDF show the new date.`
              : "Choose the last day the family can accept it. Their link and PDF show the date."}
          </DialogDescription>
        </DialogHeader>
        <Field label="Valid until" htmlFor="quote-extend-date">
          <DatePicker id="quote-extend-date" value={value} fromDate={new Date()} onChange={setValue} />
        </Field>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button
            disabled={!value || extend.isPending}
            onClick={() =>
              extend.mutate(value, {
                onSuccess: (r) => {
                  toast.success(`Valid until ${formatDate(r.valid_until)}`);
                  onOpenChange(false);
                },
                onError: (e) => toast.error(e instanceof ApiError ? e.message : "Couldn't extend it."),
              })
            }
          >
            {extend.isPending ? "Saving…" : "Extend"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** The validity warning on the booking's quotation: remind the family on WhatsApp, or extend. */
export function ValidityNotice({
  q,
  manage,
  onExtend,
}: {
  q: S["QuotationOut"];
  manage: boolean;
  onExtend: () => void;
}) {
  const remind = useQuoteExpiryReminder(q.id);
  const notice = validityNotice(
    q,
    q.versions.some((v) => v.sent_at),
  );
  if (!notice) return null;
  const danger = notice.tone === "danger";
  return (
    <div
      role="status"
      className={
        danger
          ? "border-danger/30 bg-danger-subtle rounded-lg border px-3 py-2 text-sm"
          : "border-warning/30 bg-warning-subtle rounded-lg border px-3 py-2 text-sm"
      }
    >
      <p className={`flex items-center gap-1.5 font-medium ${danger ? "text-danger" : "text-warning"}`}>
        <CalendarClock className="size-4" aria-hidden />
        {notice.text}
      </p>
      {manage ? (
        <div className="mt-2 flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="outline"
            disabled={remind.isPending}
            onClick={() => {
              // Open the tab now, while the click still counts, so pop-up blockers allow it.
              const tab = window.open("", "_blank");
              if (tab) tab.opener = null;
              remind.mutate(undefined, {
                onSuccess: (r) => {
                  if (tab) tab.location.href = r.whatsapp_url;
                  else window.location.href = r.whatsapp_url;
                },
                onError: (e) => {
                  tab?.close();
                  toast.error(e instanceof ApiError ? e.message : "Couldn't prepare the reminder.");
                },
              });
            }}
          >
            <MessageCircle className="size-4" aria-hidden /> Remind on WhatsApp
          </Button>
          <Button size="sm" variant="outline" onClick={onExtend}>
            Extend the date
          </Button>
        </div>
      ) : null}
    </div>
  );
}
