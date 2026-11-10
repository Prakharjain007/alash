import type { ReactNode } from "react";

import { FilmStrip } from "@/components/film-strip";
import { PRODUCT_NAME } from "@/lib/brand";

const SAMPLE = [
  { key: "haldi", name: "Haldi", event_date: "2026-12-10" },
  { key: "mehendi", name: "Mehendi", event_date: "2026-12-10" },
  { key: "sangeet", name: "Sangeet", event_date: "2026-12-11" },
  { key: "wedding", name: "Wedding", event_date: "2026-12-12", highlight: true },
  { key: "reception", name: "Reception", event_date: "2026-12-13" },
];

/** Split screen: the brand side with the film strip (wide screens only), and the form card. */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="bg-paper grid min-h-dvh lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="bg-oxblood text-paper relative hidden flex-col justify-between overflow-hidden p-10 lg:flex">
        <p className="text-section font-semibold">{PRODUCT_NAME}</p>
        <div className="space-y-8">
          <p className="max-w-md text-4xl leading-[1.1] font-semibold tracking-tight text-balance">
            Every function of every wedding, booked, staffed and on one calendar.
          </p>
          <FilmStrip frames={SAMPLE} size="lg" label="Example wedding functions" className="-mr-10" />
        </div>
        <p className="text-paper/70 max-w-sm text-sm">
          Built for wedding studios: bookings, crew, billing, family photo selection and guest delivery.
        </p>
      </aside>
      <main id="main" className="flex flex-col items-center justify-center gap-6 px-4 py-10 sm:px-6">
        <p className="text-ink text-section font-semibold lg:hidden">{PRODUCT_NAME}</p>
        <div className="bg-surface border-line w-full max-w-md rounded-lg border p-6 sm:p-8">{children}</div>
      </main>
    </div>
  );
}
