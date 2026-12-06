import { GlassCard } from "@/components/marketing/glass";
import { formatPaise } from "@/lib/format";

import type { Pack } from "./plan-format";

/** Guest face-search event packs, priced from the API. */
export function PackCards({ packs }: { packs: Pack[] }) {
  return (
    <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
      {packs.map((k) => {
        const tba = k.price_placeholder || k.price_paise === null;
        return (
          <li key={k.id} className="flex">
            <GlassCard className="flex w-full items-center gap-5 p-6">
              <p className="font-display text-site-accent w-20 shrink-0 text-center text-5xl leading-none font-semibold lining-nums tabular-nums">
                {k.events}
              </p>
              <div className="border-canvas-line min-w-0 border-l pl-5">
                <h3 className="text-fg text-base font-semibold">{k.name}</h3>
                <p className="text-fg-muted text-sm">
                  {k.events === 1 ? "face-search event" : "face-search events"}
                </p>
                <p className="text-fg mt-3 text-sm font-medium tabular-nums">
                  {tba ? (
                    <span className="text-fg-soft">Price to be announced</span>
                  ) : (
                    <>
                      {formatPaise(k.price_paise)}{" "}
                      <span className="text-fg-muted font-normal">
                        plus {formatPaise(k.gst_paise ?? 0)} GST
                      </span>
                    </>
                  )}
                </p>
              </div>
            </GlassCard>
          </li>
        );
      })}
    </ul>
  );
}
