/** A round face crop from a photo's signed thumbnail. `box` is [x, y, w, h] as fractions of the image. */
export function FaceCrop({ url, box }: { url: string | null; box: number[] | null }) {
  if (!url || !box) return <div className="bg-line aspect-square rounded-full" />;
  const [x, y, w, h] = box;
  const size = Math.max(w, h) * 1.4;
  const scale = 100 / (size * 100);
  return (
    // clip-path as well as overflow: a scaled, absolutely placed image can escape a rounded
    // overflow clip while it is composited, showing as a square behind the circle.
    <div className="bg-line relative isolate aspect-square overflow-hidden rounded-full select-none [clip-path:circle(50%)]">
      {/* eslint-disable-next-line @next/next/no-img-element -- signed image URL */}
      <img
        decoding="async"
        src={url}
        alt=""
        loading="lazy"
        draggable={false}
        className="absolute max-w-none"
        style={{
          width: `${scale * 100}%`,
          left: `${-(x + w / 2 - size / 2) * scale * 100}%`,
          top: `${-(y + h / 2 - size / 2) * scale * 100}%`,
        }}
      />
    </div>
  );
}
