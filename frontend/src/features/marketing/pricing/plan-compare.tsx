import { Check } from "lucide-react";
import type { ReactNode } from "react";

import { GlassPanel } from "@/components/marketing/glass-panel";
import { cn } from "@/lib/utils";

import { aiLimit, featuredIndex, galleryLength, liveLimit, priceView, type Plan } from "./plan-format";

const yes = (
  <span className="inline-flex items-center gap-1.5">
    <Check aria-hidden className="text-site-accent size-5" />
    <span className="sr-only">Included</span>
  </span>
);

/** Rows built only from catalogue fields plus what is true of every plan. */
function rows(): { label: string; cell: (p: Plan) => ReactNode }[] {
  return [
    {
      label: "Price",
      cell: (p) => {
        const v = priceView(p);
        return v.kind === "tba" ? (
          <span className="text-fg-soft">To be announced</span>
        ) : v.kind === "free" ? (
          "Free"
        ) : (
          <>
            {v.amount} <span className="text-fg-soft">{v.per}</span>
          </>
        );
      },
    },
    { label: "Weddings live at once", cell: liveLimit },
    { label: "Guest face-search events", cell: aiLimit },
    { label: "Each gallery stays up", cell: (p) => galleryLength(p.gallery_days) },
    { label: "Every feature included", cell: () => yes },
    { label: "Unlimited team members", cell: () => yes },
    { label: "GST invoice for every payment", cell: () => yes },
  ];
}

/** A side-by-side table of the plans' limits; scrolls inside its own frame on phones. */
export function PlanCompare({ plans }: { plans: Plan[] }) {
  const featured = featuredIndex(plans.length);
  const hot = (i: number) => i === featured && "bg-site-accent/10";

  return (
    <GlassPanel className="overflow-hidden p-0">
      <div
        role="region"
        aria-labelledby="compare-caption"
        tabIndex={0}
        className="overflow-x-auto focus-visible:outline-2 focus-visible:-outline-offset-2"
      >
        <table className="w-full min-w-[34rem] border-collapse text-sm">
          <caption id="compare-caption" className="sr-only">
            Plans compared by limits
          </caption>
          <thead>
            <tr className="border-canvas-line border-b">
              <td className="bg-canvas-raised sticky left-0 z-10 w-[38%] py-5 pr-3 pl-5 sm:pl-7" />
              {plans.map((p, i) => (
                <th
                  key={p.id}
                  scope="col"
                  className={cn("px-4 py-5 text-left align-bottom font-semibold", hot(i))}
                >
                  <span className={cn("block text-base", i === featured ? "text-site-accent" : "text-fg")}>
                    {p.name}
                  </span>
                  {i === featured ? (
                    <span className="text-fg-soft text-xs font-normal">Recommended</span>
                  ) : null}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows().map((r) => (
              <tr key={r.label} className="border-canvas-line border-b last:border-b-0">
                <th
                  scope="row"
                  className="bg-canvas-raised text-fg-soft sticky left-0 z-10 py-4 pr-3 pl-5 text-left font-normal sm:pl-7"
                >
                  {r.label}
                </th>
                {plans.map((p, i) => (
                  <td key={p.id} className={cn("text-fg px-4 py-4 font-medium tabular-nums", hot(i))}>
                    {r.cell(p)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </GlassPanel>
  );
}
