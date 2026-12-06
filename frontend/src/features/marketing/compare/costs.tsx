import { GlassPanel } from "@/components/marketing/glass-panel";

import { COSTS, type CostArt } from "./data";

/**
 * How Studio Slate keeps running costs low, each point with a small line drawing. The points
 * reflect real design decisions (CLAUDE.md, docs/STORAGE_DESIGN.md); none promises a price.
 */

const line = "fill-none stroke-current";

/** Small decorative drawings, all from the app palette tokens via currentColor. */
function Art({ kind }: { kind: CostArt }) {
  switch (kind) {
    case "drive":
      return (
        <svg aria-hidden viewBox="0 0 160 96" className="h-24 w-40">
          <g className="text-fg-muted" strokeWidth="1.5">
            <rect x="14" y="14" width="26" height="20" rx="3" className={line} />
            <rect x="20" y="40" width="26" height="20" rx="3" className={line} />
            <rect x="12" y="66" width="26" height="20" rx="3" className={line} />
          </g>
          <path
            d="M52 50h34m-8-7 8 7-8 7"
            strokeWidth="1.75"
            strokeLinecap="round"
            className={`${line} text-fg-soft`}
          />
          <g className="text-site-accent" strokeWidth="2">
            <path
              d="M98 30h18l6 7h26a4 4 0 0 1 4 4v38a4 4 0 0 1-4 4H98a4 4 0 0 1-4-4V34a4 4 0 0 1 4-4z"
              className={line}
            />
            <path d="M94 46h58" className={line} />
          </g>
          <path
            d="m114 63 7 7 14-14"
            strokeWidth="2.25"
            strokeLinecap="round"
            className={`${line} text-fg`}
          />
        </svg>
      );
    case "flat":
      return (
        <svg aria-hidden viewBox="0 0 160 96" className="h-24 w-40">
          <g className="text-fg-muted" strokeWidth="1.5">
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <rect key={i} x={10 + i * 24} y="16" width="18" height="18" rx="3" className={line} />
            ))}
          </g>
          <g className="text-fg-soft" strokeWidth="1.5">
            {[0, 1, 2, 3].map((i) => (
              <g key={i} className={line}>
                <circle cx={28 + i * 34} cy="50" r="6" />
                <path d={`M${18 + i * 34} 68a10 10 0 0 1 20 0`} />
              </g>
            ))}
          </g>
          <path d="M10 84h140" strokeWidth="2.5" strokeLinecap="round" className={`${line} text-accent`} />
        </svg>
      );
    case "light":
      return (
        <svg aria-hidden viewBox="0 0 160 96" className="h-24 w-40">
          <rect
            x="8"
            y="12"
            width="70"
            height="52"
            rx="4"
            strokeWidth="1.5"
            className={`${line} text-fg-muted`}
          />
          <path d="M8 52 30 34l16 14 12-9 20 16" strokeWidth="1.5" className={`${line} text-fg-muted`} />
          <path
            d="M84 40h12m-5-5 5 5-5 5"
            strokeWidth="1.75"
            strokeLinecap="round"
            className={`${line} text-fg-soft`}
          />
          <rect
            x="104"
            y="14"
            width="36"
            height="66"
            rx="7"
            strokeWidth="2"
            className={`${line} text-accent`}
          />
          <rect
            x="110"
            y="26"
            width="24"
            height="18"
            rx="2"
            strokeWidth="1.5"
            className={`${line} text-fg`}
          />
          <g className="fill-site-accent">
            <rect x="111" y="64" width="3" height="6" rx="1" />
            <rect x="116" y="61" width="3" height="9" rx="1" />
            <rect x="121" y="58" width="3" height="12" rx="1" />
            <rect x="126" y="55" width="3" height="15" rx="1" />
          </g>
        </svg>
      );
    case "reply":
      return (
        <svg aria-hidden viewBox="0 0 160 96" className="h-24 w-40">
          <path
            d="M14 14h70a6 6 0 0 1 6 6v18a6 6 0 0 1-6 6H30l-10 8v-8h-6a6 6 0 0 1-6-6V20a6 6 0 0 1 6-6z"
            strokeWidth="1.5"
            className={`${line} text-fg-soft`}
          />
          <path
            d="M22 26h46M22 34h30"
            strokeWidth="1.5"
            strokeLinecap="round"
            className={`${line} text-fg-muted`}
          />
          <path
            d="M76 48h70a6 6 0 0 1 6 6v20a6 6 0 0 1-6 6h-6v8l-10-8H76a6 6 0 0 1-6-6V54a6 6 0 0 1 6-6z"
            strokeWidth="2"
            className={`${line} text-accent`}
          />
          <g className="text-fg" strokeWidth="1.5">
            <rect x="80" y="56" width="14" height="14" rx="2" className={line} />
            <rect x="98" y="56" width="14" height="14" rx="2" className={line} />
          </g>
          <path
            d="m120 66 4 4 9-9m-4 9 9-9"
            strokeWidth="1.75"
            strokeLinecap="round"
            className={`${line} text-accent`}
          />
        </svg>
      );
  }
}

export function CostPoints() {
  return (
    <ul className="grid gap-5 md:grid-cols-2">
      {COSTS.map((p) => (
        <li key={p.title}>
          <GlassPanel className="flex h-full flex-col gap-6 p-6 sm:p-8 lg:flex-row lg:items-start">
            <div className="bg-canvas/60 border-canvas-line grid shrink-0 place-items-center rounded-2xl border px-3 py-2">
              <Art kind={p.art} />
            </div>
            <div>
              <h3 className="text-fg text-lg leading-7 font-semibold">{p.title}</h3>
              <p className="text-fg-soft mt-2 text-sm leading-6">{p.body}</p>
            </div>
          </GlassPanel>
        </li>
      ))}
    </ul>
  );
}
