import { cn } from "@/lib/utils";

export type FilterChip<V extends string> = { value: V; label: string; count?: number };

/**
 * One-of-many quick filters as pill toggles with counts ("New 3", "Lost 1"). A labelled group of
 * pressed/unpressed buttons, so screen readers hear the state; the selected chip is oxblood.
 */
export function FilterChips<V extends string>({
  label,
  chips,
  value,
  onChange,
  className,
}: {
  label: string;
  chips: FilterChip<V>[];
  value: V;
  onChange: (value: V) => void;
  className?: string;
}) {
  return (
    <div role="group" aria-label={label} className={cn("flex flex-wrap gap-2", className)}>
      {chips.map((chip) => {
        const active = chip.value === value;
        return (
          <button
            key={chip.value}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(chip.value)}
            className={cn(
              "focus-visible:ring-ring/50 inline-flex h-11 items-center gap-2 rounded-full border px-3.5 text-sm font-medium transition-[background-color,color,border-color,box-shadow] duration-150 outline-none focus-visible:ring-3 sm:h-9",
              active
                ? "bg-primary text-paper shadow-cta border-transparent font-semibold"
                : "border-line-strong bg-surface text-ink-soft hover:border-rani/40 hover:bg-champagne-subtle hover:text-rani-deep",
            )}
          >
            {chip.label}
            {chip.count !== undefined ? (
              <span
                className={cn(
                  "min-w-5 rounded-full px-1.5 text-center text-xs leading-5 font-semibold tabular-nums",
                  active ? "text-rani-deep bg-white/90" : "bg-surface-sunken text-ink-soft",
                )}
              >
                {chip.count}
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
