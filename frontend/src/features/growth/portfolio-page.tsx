"use client";

import { useQuery } from "@tanstack/react-query";
import { Mail, MapPin, MessageCircle } from "lucide-react";

import { PoweredBy } from "@/components/layout/brand";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { whatsappLink } from "@/lib/format";
import type { S } from "@/features/studio-data";

import { BrandBar, EnquireButton } from "../gallery/client/shared";

/** A contact link sized for thumbs (44px). */
const CONTACT =
  "border-line-strong bg-surface text-ink hover:bg-surface-sunken inline-flex h-11 items-center gap-2 rounded-lg border px-4 text-sm font-medium";

/** The studio's public portfolio page (/p/<slug>): featured galleries plus an enquiry form. */
export function PortfolioPage({ slug }: { slug: string }) {
  const page = useQuery({
    queryKey: ["public-portfolio", slug],
    queryFn: () => call(api.GET("/api/v1/public/studios/{slug}", { params: { path: { slug } } })),
    retry: false,
  });
  if (page.isPending)
    return (
      <main
        aria-busy="true"
        className="bg-paper text-ink-soft flex min-h-dvh items-center justify-center text-sm"
      >
        Loading…
      </main>
    );
  if (page.isError) {
    return (
      <main className="bg-paper flex min-h-dvh items-center justify-center px-5 text-center">
        <p role="alert" className="text-ink max-w-sm">
          {page.error instanceof ApiError ? page.error.message : "This page isn't available."}
        </p>
      </main>
    );
  }
  const p = page.data;
  const links = [
    ["Instagram", p.instagram],
    ["Facebook", p.facebook],
    ["YouTube", p.youtube],
    ["Website", p.website],
  ].filter((l): l is [string, string] => Boolean(l[1]));
  return (
    <div className="bg-paper text-ink min-h-dvh">
      <header className="bg-surface border-line border-b">
        <div className="mx-auto max-w-5xl px-4 sm:px-6">
          {p.logo_url ? (
            <BrandBar name={p.studio_name} logoUrl={p.logo_url} brandColor={p.brand_color} />
          ) : (
            <div aria-hidden className="h-1 w-full" style={{ background: p.brand_color ?? "#351019" }} />
          )}
          <div className="space-y-5 pt-6 pb-10 sm:pt-10 sm:pb-14">
            <div className="space-y-2">
              <h1 className="text-4xl leading-tight font-semibold tracking-tight text-balance sm:text-5xl">
                {p.studio_name}
              </h1>
              {p.city ? (
                <p className="text-ink-soft flex items-center gap-1.5">
                  <MapPin className="size-4" aria-hidden />
                  {p.city}
                </p>
              ) : null}
            </div>
            {p.bio ? (
              <p className="max-w-prose text-lg leading-relaxed whitespace-pre-line">{p.bio}</p>
            ) : null}
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <EnquireButton
                primary
                studioName={p.studio_name}
                className="w-full sm:w-auto sm:px-6"
                post={(body) =>
                  call(
                    api.POST("/api/v1/public/studios/{slug}/enquiries", {
                      params: { path: { slug } },
                      body: body as S["EnquiryIn"],
                    }),
                  )
                }
              />
              {p.phone ? (
                <a
                  className={CONTACT}
                  href={whatsappLink(p.phone, `Hi ${p.studio_name}, I saw your portfolio.`)}
                  target="_blank"
                  rel="noopener"
                >
                  <MessageCircle className="size-4" aria-hidden />
                  WhatsApp
                </a>
              ) : null}
              {p.email ? (
                <a className={CONTACT} href={`mailto:${p.email}`}>
                  <Mail className="size-4" aria-hidden />
                  <span className="max-w-[16rem] truncate">{p.email}</span>
                </a>
              ) : null}
            </div>
            {links.length ? (
              <ul className="flex flex-wrap gap-x-1" aria-label="Elsewhere">
                {links.map(([label, url]) => (
                  <li key={label}>
                    <a
                      className="text-ink-soft hover:text-ink inline-flex h-11 items-center px-2 text-sm underline underline-offset-4 first:pl-0"
                      href={url}
                      target="_blank"
                      rel="noopener nofollow"
                    >
                      {label}
                    </a>
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-5xl space-y-4 px-4 pt-10 pb-20 sm:px-6">
        <h2 className="text-section font-semibold">Recent work</h2>
        {p.galleries.length ? (
          <ul className="grid gap-x-6 gap-y-8 sm:grid-cols-2">
            {p.galleries.map((g, i) => (
              <li key={i} className="space-y-2">
                {g.cover_url ? (
                  // eslint-disable-next-line @next/next/no-img-element -- signed cover URL
                  <img
                    src={g.cover_url}
                    alt={g.title}
                    loading="lazy"
                    className="aspect-[3/2] w-full rounded-lg object-cover"
                  />
                ) : (
                  <div className="bg-surface-sunken aspect-[3/2] w-full rounded-lg" />
                )}
                <p className="text-subsection font-medium">{g.title}</p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-ink-soft border-line rounded-lg border border-dashed px-5 py-10 text-center text-sm">
            New work coming soon.
          </p>
        )}
      </main>
      <PoweredBy className="text-ink-muted" />
    </div>
  );
}
