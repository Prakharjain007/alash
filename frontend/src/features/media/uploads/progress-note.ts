/** "42 Mbps, about 18 min left": how an upload is going, or "" while there's nothing to go by. */
export function progressNote(bytesPerSecond: number, bytesLeft: number): string {
  if (bytesPerSecond <= 0) return "";
  const mbps = (bytesPerSecond * 8) / 1e6;
  const speed = mbps >= 10 ? Math.round(mbps) : Math.max(0.1, Math.round(mbps * 10) / 10);
  const minutes = Math.ceil(bytesLeft / bytesPerSecond / 60);
  const hours = Math.floor(minutes / 60);
  // rounded to 5 minutes past the hour: a long estimate isn't more exact than that
  const rest = Math.round((minutes % 60) / 5) * 5;
  const left =
    minutes <= 1
      ? "about a minute"
      : minutes < 60
        ? `about ${minutes} min`
        : rest === 60
          ? `about ${hours + 1} h`
          : `about ${hours} h${rest ? ` ${rest} min` : ""}`;
  return `${speed} Mbps, ${left} left`;
}
