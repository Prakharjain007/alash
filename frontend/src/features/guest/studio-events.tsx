"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import Link from "next/link";

import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";

/**
 * Where the studio's one QR code lands: the studio's listed events. Choosing one opens that
 * event's guest page (consent, then selfie), so every search still stays inside one event.
 */
export function StudioEvents({ code }: { code: string }) {
  const page = useQuery({
    queryKey: ["studio-qr", code],
    queryFn: () => call(api.GET("/api/v1/s/{code}", { params: { path: { code } } })),
    retry: false,
  });
  return (
    <main id="main" className="bg-paper text-ink min-h-dvh px-4 py-10 sm:py-16">
      <div className="mx-auto w-full max-w-lg space-y-6">
        {page.isPending ? <RowsSkeleton rows={3} /> : null}
        {page.isError ? <ErrorState error={page.error} /> : null}
        {page.data ? (
          <>
            <header className="flex items-center gap-3">
              {page.data.studio_logo_url ? (
                // eslint-disable-next-line @next/next/no-img-element -- signed logo URL
                <img
                  src={page.data.studio_logo_url}
                  alt=""
                  className="border-line size-12 rounded-xl border bg-white object-contain p-1"
                />
              ) : null}
              <div>
                <p className="text-ink-soft text-sm">{page.data.studio_name}</p>
                <h1 className="text-title font-semibold">Find your photos</h1>
              </div>
            </header>
            {page.data.events.length ? (
              <>
                <p className="text-ink-soft text-sm">
                  Choose your event. Next you&apos;ll agree to how your selfie is used, then take one.
                </p>
                <ul className="space-y-2" aria-label="Events">
                  {page.data.events.map((e) => (
                    <li key={e.guest_code}>
                      <Link
                        href={`/guest/${e.guest_code}`}
                        className="bg-surface border-line shadow-card hover:border-line-strong flex min-h-16 items-center gap-3 rounded-2xl border px-5 py-3 transition-colors"
                      >
                        <span className="min-w-0 flex-1">
                          <span className="text-ink block font-medium">{e.title}</span>
                          {e.first_date ? (
                            <span className="text-ink-muted text-caption block">
                              {formatDate(e.first_date)}
                            </span>
                          ) : null}
                        </span>
                        <ChevronRight className="text-ink-muted size-5 shrink-0" aria-hidden />
                      </Link>
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <p className="bg-surface border-line rounded-2xl border px-5 py-4 text-sm">
                No events are listed here right now. Ask {page.data.studio_name} for your event&apos;s code.
              </p>
            )}
            <p className="text-ink-soft text-sm">
              Have an event code from a poster?{" "}
              <Link href="/guest" className="text-burgundy font-medium underline underline-offset-4">
                Enter the code
              </Link>
            </p>
          </>
        ) : null}
      </div>
    </main>
  );
}
