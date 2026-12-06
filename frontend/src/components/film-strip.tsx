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

export function FilmStrip({
  frames,
  size = "md",
  className,
  label,
}: {
  frames: Frame[];
  size?: "sm" | "md";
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
            aria-label={`${frame.name}, ${date.weekday} ${date.day} ${date.month} ${date.year}${frame.tentative ? ", tentative" : ""}${frame.highlight ? ", next up" : ""}`}
          >
            <time className="film-frame__date" dateTime={frame.event_date}>
              <span className="film-frame__day">{date.day}</span>
              <span className="film-frame__month">{date.month}</span>
            </time>
            <span className="film-frame__meta">
              {date.weekday} {date.year}
            </span>
            <span className="film-frame__name">{frame.name}</span>
            {frame.highlight || frame.tentative ? (
              <span className="film-frame__status">
                {frame.highlight && frame.tentative
                  ? "Next up · Tentative"
                  : frame.highlight
                    ? "Next up"
                    : "Tentative"}
              </span>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}
