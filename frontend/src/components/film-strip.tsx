import { cn } from "@/lib/utils";
import { formatShortDate } from "@/lib/format";

export type Frame = {
  key: string;
  name: string;
  /** Null while the date is to be decided. */
  event_date: string | null;
  tentative?: boolean;
  highlight?: boolean;
};

/**
 * A wedding's functions as frames on a strip of film: the product's signature element.
 * Dates are printed like film edge markings; the highlighted frame is the next one up.
 */
export function FilmStrip({
  frames,
  size = "md",
  className,
  label,
}: {
  frames: Frame[];
  size?: "sm" | "md" | "lg" | "xl";
  className?: string;
  label?: string;
}) {
  if (frames.length === 0) return null;
  return (
    <div
      role="list"
      aria-label={label ?? "Functions"}
      className={cn("film-strip", `film-strip--${size}`, className)}
    >
      {frames.map((frame) => {
        if (!frame.event_date)
          return (
            <div
              role="listitem"
              key={frame.key}
              className="film-frame"
              aria-label={`${frame.name}, date to be decided`}
            >
              <span className="film-frame__date">
                <span className="film-frame__day">TBD</span>
              </span>
              <span className="film-frame__meta">Date to be decided</span>
              <span className="film-frame__name">{frame.name}</span>
            </div>
          );
        const date = formatShortDate(frame.event_date);
        return (
          <div
            role="listitem"
            key={frame.key}
            className={cn("film-frame", frame.highlight && "film-frame--next")}
            aria-label={`${frame.name}, ${date.weekday} ${date.day} ${date.month} ${date.year}${frame.tentative ? ", tentative" : ""}`}
          >
            <span className="film-frame__date">
              <span className="film-frame__day">{date.day}</span>
              <span className="film-frame__month">{date.month}</span>
            </span>
            <span className="film-frame__meta">
              {date.weekday} {date.year}
              {frame.tentative ? ", tentative" : ""}
            </span>
            <span className="film-frame__name">{frame.name}</span>
          </div>
        );
      })}
    </div>
  );
}
