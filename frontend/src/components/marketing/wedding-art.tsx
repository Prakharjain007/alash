import { cn } from "@/lib/utils";

/**
 * Wedding line art for the marketing site, drawn like an invitation card: a mandap arch with
 * hanging garlands and a couple (bride in lehenga and dupatta, groom in sherwani and safa)
 * exchanging garlands. Decorative only; colours come from the band's tokens (accent, fg, canvas).
 * Never a photo: the site shows no wedding photos (CLAUDE.md hard rule 1).
 */
export function CoupleArt({ className }: { className?: string }) {
  const line = { fill: "none", stroke: "currentColor", strokeWidth: 1.6, strokeLinecap: "round" as const };
  return (
    <svg aria-hidden viewBox="0 0 320 360" className={cn("text-fg", className)}>
      {/* Mandap arch, double line */}
      <g className="text-site-accent">
        <path d="M34 352V150a126 126 0 0 1 252 0v202" {...line} strokeWidth={2} />
        <path d="M48 352V152a112 112 0 0 1 224 0v200" {...line} strokeWidth={1} opacity={0.6} />
        {/* Hanging garlands */}
        {[96, 128, 160, 192, 224].map((x, i) => (
          <g key={x}>
            <path
              d={`M${x} ${i === 2 ? 40 : 52}v${i % 2 ? 46 : 34}`}
              {...line}
              strokeWidth={1}
              opacity={0.7}
            />
            {Array.from({ length: i % 2 ? 6 : 4 }, (_, k) => (
              <circle
                key={k}
                cx={x}
                cy={(i === 2 ? 46 : 58) + k * 8}
                r={2.4}
                fill="currentColor"
                opacity={0.85}
              />
            ))}
          </g>
        ))}
        {/* Garland swag across the arch */}
        <path d="M60 112q100 46 200 0" {...line} strokeWidth={1.2} strokeDasharray="1 6" />
      </g>

      {/* Ground line */}
      <path d="M20 352h280" {...line} strokeWidth={1} opacity={0.4} />

      {/* Bride */}
      <g>
        <path d="M122 146c-4 30-2 52 0 60l-30 138h88l-24-138c3-10 4-32 0-60z" className="fill-site-accent/15" />
        <path d="M122 146c-4 30-2 52 0 60l-30 138h88l-24-138c3-10 4-32 0-60z" {...line} />
        <path d="M96 296q42 14 80 0M100 320q40 12 76 0" {...line} strokeWidth={1} opacity={0.6} />
        <circle cx="139" cy="124" r="15" {...line} />
        {/* Dupatta over the head and down the back */}
        <path d="M120 120c2-24 36-30 42-4M120 120c-10 40-16 110-22 150" {...line} className="text-site-accent" />
        <path d="M134 206h12" {...line} strokeWidth={1} />
        {/* Arm reaching to the groom */}
        <path d="M152 158c8 18 14 32 20 44" {...line} />
      </g>

      {/* Groom */}
      <g>
        <path d="M196 148h30l6 150h-42z" className="fill-fg/10" />
        <path d="M196 148h30l6 150h-42z" {...line} />
        <path d="M211 150v148" {...line} strokeWidth={1} opacity={0.5} />
        {[168, 184, 200, 216].map((y) => (
          <circle key={y} cx="211" cy={y} r="1.6" fill="currentColor" />
        ))}
        <path d="M200 298l-2 54M222 298l2 54" {...line} />
        <circle cx="211" cy="124" r="15" {...line} />
        {/* Safa with its tail */}
        <path
          d="M195 120c0-16 32-20 32 0M195 120h32M226 116c10 6 14 18 10 30"
          {...line}
          className="text-site-accent"
        />
        {/* Arm reaching to the bride */}
        <path d="M197 160c-8 16-14 30-20 42" {...line} />
      </g>

      {/* Garland held between them */}
      <path
        d="M172 202q4 22 5 0"
        {...line}
        className="text-site-accent"
        strokeWidth={2.2}
        strokeDasharray="0.5 4.5"
      />
      <circle cx="175" cy="204" r="3" className="fill-site-accent" />
    </svg>
  );
}
