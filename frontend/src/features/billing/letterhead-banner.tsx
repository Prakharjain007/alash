"use client";

import { Stamp } from "lucide-react";
import Link from "next/link";
import { useCallback, useState } from "react";

import { Button, buttonVariants } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useCan, useMe } from "@/features/auth/me-context";

const LATER = "slate.letterhead-later";

/**
 * True until the studio has a letterhead (in India with its state, which GST needs; elsewhere with an
 * address) for people who handle billing. Quotations, invoices and receipts print the letterhead, so
 * we ask when the first one is started rather than showing a banner on every page.
 */
function useNeedsLetterhead(): boolean {
  const me = useMe();
  const can = useCan();
  const studio = me.active_studio;
  return Boolean(studio?.onboarding_completed && !studio.letterhead_ready && can("billing.manage"));
}

function LetterheadDialog({
  open,
  what,
  onLater,
  onOpenChange,
}: {
  open: boolean;
  what: string;
  onLater: () => void;
  onOpenChange: (open: boolean) => void;
}) {
  const me = useMe();
  const gst = me.active_studio?.country === "IN" ? ", state and GSTIN" : "";
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <span
            aria-hidden
            className="bg-champagne-wash text-champagne-deep mb-1 flex size-10 items-center justify-center rounded-xl"
          >
            <Stamp className="size-5" />
          </span>
          <DialogTitle>Add your letterhead before this {what}?</DialogTitle>
          <DialogDescription>
            Your {what} prints your business name, address{gst} from the letterhead. It takes a minute, and
            every quotation, invoice and receipt after this uses it.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => {
              sessionStorage.setItem(LATER, "1");
              onLater();
            }}
          >
            Not now
          </Button>
          <Link href="/settings/billing#letterheads" className={buttonVariants()}>
            Set up letterhead
          </Link>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** Asks once on arrival (the new-invoice page), unless the person chose "Not now" this session. */
export function LetterheadAsk({ what }: { what: string }) {
  const needs = useNeedsLetterhead();
  const [later, setLater] = useState(
    () => typeof window !== "undefined" && Boolean(sessionStorage.getItem(LATER)),
  );
  const [closed, setClosed] = useState(false);
  return (
    <LetterheadDialog
      open={needs && !later && !closed}
      what={what}
      onLater={() => setLater(true)}
      onOpenChange={(open) => setClosed(!open)}
    />
  );
}

/**
 * For a button that starts a document: `guard(go)` runs `go` at once when a letterhead exists (or the
 * person said "Not now"); otherwise it asks first, and "Not now" carries on with `go`.
 */
export function useLetterheadGuard(what: string) {
  const needs = useNeedsLetterhead();
  const [pending, setPending] = useState<(() => void) | null>(null);
  const guard = useCallback(
    (go: () => void) => {
      if (needs && !sessionStorage.getItem(LATER)) setPending(() => go);
      else go();
    },
    [needs],
  );
  const dialog = (
    <LetterheadDialog
      open={pending !== null}
      what={what}
      onLater={() => {
        pending?.();
        setPending(null);
      }}
      onOpenChange={(open) => (open ? null : setPending(null))}
    />
  );
  return { guard, dialog };
}
