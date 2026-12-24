"use client";

import { Lock } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { ProgressMeter } from "@/components/shared/progress-meter";
import { TONE_TILE } from "@/components/shared/tone";
import { buttonVariants } from "@/components/ui/button-variants";
import { PLAN_PAGE } from "@/lib/notify";
import { cn } from "@/lib/utils";
import {
  type Feature,
  FEATURE_LABELS,
  LIMIT_LABELS,
  type LimitKey,
  limitShare,
  nearLimit,
  useEntitlements,
} from "./entitlements";

/**
 * Shows `children` when the studio's plan includes `feature`, otherwise a quiet locked card that says
 * what the feature is and links to the plans page. The server refuses the action either way; this
 * only saves the studio from filling in a form it can't save.
 */
export function PlanLock({
  feature,
  description,
  children,
}: {
  feature: Feature;
  description?: string;
  children: ReactNode;
}) {
  const { has, isPending } = useEntitlements();
  if (isPending || has(feature)) return <>{children}</>;
  return (
    <div className="border-line bg-surface flex flex-col gap-3 rounded-xl border p-5 sm:flex-row sm:items-center">
      <span className={cn("flex size-10 shrink-0 items-center justify-center rounded-xl", TONE_TILE.gold)}>
        <Lock className="size-5" aria-hidden />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-ink font-medium">{FEATURE_LABELS[feature]} isn&apos;t in your plan</p>
        <p className="text-ink-muted text-sm">
          {description ?? "Upgrade your plan to turn it on. Everything you have stays as it is."}
        </p>
      </div>
      <Link href={PLAN_PAGE} className={buttonVariants({ size: "sm" })}>
        See plans
      </Link>
    </div>
  );
}

/** One limit's meter. Shown from 80% used (or always with `always`), so a limit never comes as a surprise. */
export function LimitMeter({ limit, always = false }: { limit: LimitKey; always?: boolean }) {
  const { limits } = useEntitlements();
  const u = limits.find((l) => l.key === limit);
  if (!u) return null;
  const share = limitShare(u);
  if (share === null || (!always && !nearLimit(u))) return null;
  const full = u.used >= (u.allowed ?? 0);
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="text-ink-soft">{LIMIT_LABELS[limit]}</span>
        <span className={cn("tabular-nums", full ? "text-danger" : "text-ink")}>
          {u.used} of {u.allowed}
        </span>
      </div>
      <ProgressMeter
        value={share}
        label={LIMIT_LABELS[limit]}
        tone={full ? "danger" : share >= 80 ? "warning" : "brand"}
      />
      {nearLimit(u) ? (
        <p className="text-ink-muted text-caption">
          {full ? "You've reached this limit." : "You're close to this limit."}{" "}
          <Link href={PLAN_PAGE} className="text-burgundy underline-offset-4 hover:underline">
            See plans
          </Link>
        </p>
      ) : null}
    </div>
  );
}
