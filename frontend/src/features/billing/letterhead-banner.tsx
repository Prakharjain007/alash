"use client";

import { Stamp } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { buttonVariants } from "@/components/ui/button";
import { useCan, useMe } from "@/features/auth/me-context";

/**
 * Shown to people who handle billing until the studio has a letterhead (in India with its state, which
 * GST needs; elsewhere with an address): quotations, invoices and receipts print the letterhead.
 */
export function LetterheadBanner() {
  const me = useMe();
  const can = useCan();
  const pathname = usePathname();
  const studio = me.active_studio;
  if (!studio?.onboarding_completed || studio.letterhead_ready || !can("billing.manage")) return null;
  if (pathname.startsWith("/settings/billing")) return null; // already where it gets done

  return (
    <div
      role="status"
      className="border-warning/25 bg-warning-subtle text-ink mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-lg border px-4 py-3 text-sm"
    >
      <div className="flex min-w-0 items-start gap-2.5">
        <Stamp className="text-warning mt-0.5 size-4 shrink-0" aria-hidden />
        <p className="min-w-0">
          <strong className="font-semibold">Set up your letterhead first.</strong> Quotations, invoices and
          receipts print your business name, address{studio.country === "IN" ? ", state and GSTIN" : ""} from
          it.
        </p>
      </div>
      <Link
        href="/settings/billing#letterheads"
        className={buttonVariants({ size: "sm", variant: "outline" })}
      >
        Set up letterhead
      </Link>
    </div>
  );
}
