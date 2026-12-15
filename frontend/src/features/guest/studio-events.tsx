"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { PoweredBy } from "@/components/layout/brand";
import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";

const MIN_QUERY = 3;

/**
 * Where the studio's one QR code lands. Events are never listed: the guest types part of the
 * couple's name (3+ letters) and sees only the matching events the studio opted in, so couples'
 * names aren't on show to whoever holds the code. Choosing one opens that event's guest page
 * (consent, then selfie), so every search still stays inside one event.
 */
export function StudioEvents({ code }: { code: string }) {
  const [typed, setTyped] = useState("");
  const [q, setQ] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setQ(typed.trim()), 300);
    return () => clearTimeout(t);
  }, [typed]);
  const search = q.length >= MIN_QUERY ? q : undefined;
  const page = useQuery({
    queryKey: ["studio-qr", code, search ?? ""],
    queryFn: () => call(api.GET("/api/v1/s/{code}", { params: { path: { code }, query: { q: search } } })),
    placeholderData: keepPreviousData,
    retry: false,
  });
  return (
    <main id="main" tabIndex={-1} className="bg-paper text-ink min-h-dvh px-4 py-10 sm:py-16">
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
                <h1 className="text-title font-semibold">Spotlight</h1>
              </div>
            </header>
            <div className="space-y-1.5">
              <Label htmlFor="couple-name">Whose wedding was it?</Label>
              <Input
                id="couple-name"
                autoComplete="off"
                className="h-12 text-base"
                placeholder="Type the bride's or groom's name"
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
              />
              <p className="text-ink-muted text-caption">At least {MIN_QUERY} letters.</p>
            </div>
            {search && page.data.events.length ? (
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
            ) : search && !page.isFetching ? (
              <p role="status" className="bg-surface border-line rounded-2xl border px-5 py-4 text-sm">
                No event matches &ldquo;{search}&rdquo;. Try the other name, or ask {page.data.studio_name}{" "}
                for your event&apos;s code.
              </p>
            ) : null}
            <p className="text-ink-soft text-sm">
              Have an event code from a poster?{" "}
              <Link href="/guest" className="text-burgundy font-medium underline underline-offset-4">
                Enter the code
              </Link>
            </p>
          </>
        ) : null}
      </div>
      {page.data ? <PoweredBy className="text-ink-soft mt-6" whiteLabel={page.data.white_label} /> : null}
    </main>
  );
}
