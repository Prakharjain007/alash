"use client";

import { useQuery } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import Link from "next/link";
import { ProgressMeter } from "@/components/shared/progress-meter";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { Skeleton } from "@/components/ui/skeleton";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatPaise } from "@/lib/format";
import { PLAN_PAGE } from "@/lib/notify";
import { cn } from "@/lib/utils";
import { NEAR_LIMIT } from "./entitlements";

export const aiCreditsKey = ["subscription", "ai-credits"] as const;

/** Credits used this month, the plan's monthly credits, add-on credits and the reset date. */
export function useAiCredits() {
  return useQuery({
    queryKey: aiCreditsKey,
    queryFn: () => call(api.GET("/api/v1/subscription/ai-credits")),
    staleTime: 30_000,
  });
}

/** "1 Jan" from an ISO date, read as a calendar date (no time zone shift). */
function dayMonth(iso: string) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: "UTC" }).format(
    new Date(Date.UTC(y, m - 1, d)),
  );
}

export type AiCreditsView = {
  label: string;
  /** Share of the monthly credits used, 0–100; null when the plan's credits are unlimited. */
  share: number | null;
  tone: "brand" | "warning" | "danger";
  extra: string | null;
  /** What the studio can do once it's at 100%: buy the add-on pack, or compare plans. */
  offer: { kind: "addon"; label: string } | { kind: "plans"; label: string } | null;
};

/** What the credits bar says. Pure, so its states are tested without a server. */
export function aiCreditsView(c: S["AiCreditsOut"]): AiCreditsView {
  const resets = `resets ${dayMonth(c.resets_on)}`;
  const extra = c.addon_balance > 0 ? `${c.addon_balance} extra credits left` : null;
  if (c.monthly_limit === null)
    return { label: `${c.used} credits used, unlimited`, share: null, tone: "brand", extra, offer: null };
  const limit = c.monthly_limit;
  const share = limit === 0 ? 100 : Math.min(100, Math.round((c.used / limit) * 100));
  const full = c.used >= limit;
  const out = full && c.addon_balance === 0;
  let offer: AiCreditsView["offer"] = null;
  if (out) {
    const pack = c.addon_pack;
    offer =
      c.can_buy_addon && pack
        ? {
            kind: "addon",
            label:
              pack.price_paise === null
                ? `Add ${pack.events} credits`
                : `Add ${pack.events} credits, ${formatPaise(pack.price_paise)}`,
          }
        : { kind: "plans", label: "See plans" };
  }
  return {
    label: `${c.used} of ${limit} credits used, ${resets}`,
    share,
    tone: out ? "danger" : c.used * 100 >= limit * NEAR_LIMIT ? "warning" : "brand",
    extra,
    offer,
  };
}

/**
 * The AI credits bar, read by the assistant panel and the plan page. One credit is one model call;
 * database lookups are free. `onBuy` buys the add-on pack in place (the plan page); without it the
 * button goes to the plan page.
 */
export function AiCreditsMeter({
  onBuy,
  buying = false,
  className,
}: {
  onBuy?: (packCode: string) => void;
  buying?: boolean;
  className?: string;
}) {
  const { data, isPending, isError } = useAiCredits();
  if (isPending)
    return (
      <div className={cn("space-y-2", className)} aria-hidden>
        <Skeleton className="h-4 w-48" />
        <Skeleton className="h-2 w-full" />
      </div>
    );
  if (isError || !data) return null;
  const v = aiCreditsView(data);
  return (
    <div className={cn("space-y-1.5", className)}>
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="text-ink-soft inline-flex items-center gap-1.5">
          <Sparkles className="text-peacock size-3.5" aria-hidden />
          AI credits
        </span>
        <span className={cn("tabular-nums", v.tone === "danger" ? "text-danger" : "text-ink")}>
          {v.label}
        </span>
      </div>
      {v.share !== null ? <ProgressMeter value={v.share} label="AI credits used" tone={v.tone} /> : null}
      {v.extra ? <p className="text-ink-muted text-caption">{v.extra}, used after the monthly ones</p> : null}
      {v.offer ? (
        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <p className="text-ink-muted text-caption">
            {v.offer.kind === "addon"
              ? "This month's credits are used. Extra credits never expire."
              : "This month's credits are used. A bigger plan has more."}
          </p>
          {v.offer.kind === "addon" && onBuy && data.addon_pack?.on_sale ? (
            <Button size="sm" disabled={buying} onClick={() => onBuy(data.addon_pack!.code)}>
              {v.offer.label}
            </Button>
          ) : (
            <Link
              href={v.offer.kind === "addon" ? `${PLAN_PAGE}#ai-credits` : PLAN_PAGE}
              className={buttonVariants({ size: "sm" })}
            >
              {v.offer.label}
            </Link>
          )}
        </div>
      ) : null}
    </div>
  );
}
