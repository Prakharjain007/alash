import type { CSSProperties } from "react";

import type { S } from "@/features/studio-data";

type Quote = S["WebQuote"];

/** Font family names and URLs come from our own API; quotes and parentheses are stripped all the same. */
const safe = (v: string) => v.replace(/["()\\;{}<>]/g, "");

function fontFaces(fonts: Quote["fonts"]) {
  return fonts
    .map(
      (f) =>
        `@font-face{font-family:"${safe(f.family)}";font-weight:${Number(f.weight) || 400};font-style:${
          f.style === "italic" ? "italic" : "normal"
        };font-display:swap;src:url("${safe(f.url)}") format("woff2");}`,
    )
    .join("");
}

/**
 * The portfolio-style web quote (paid plans): the sent quotation drawn as a page in the look the
 * studio gave its PDF. Its colours and fonts are studio-chosen content, like a client gallery's
 * theme, so they come in as CSS variables from the API rather than from the app's tokens.
 */
export function WebQuote({ quote, pdfUrl }: { quote: Quote; pdfUrl: string }) {
  const c = quote.colours;
  const vars = {
    "--wq-paper": c.paper,
    "--wq-ink": c.ink,
    "--wq-soft": c.ink_soft,
    "--wq-accent": c.accent,
    "--wq-accent-ink": c.accent_ink,
    "--wq-head": c.head,
    "--wq-head-ink": c.head_ink,
    "--wq-tint": c.tint,
    "--wq-line": c.line,
    "--wq-heading": quote.heading_family,
    "--wq-body": quote.body_family,
  } as CSSProperties;
  const heading: CSSProperties = {
    fontFamily: "var(--wq-heading)",
    textTransform: quote.capitals ? "uppercase" : undefined,
    letterSpacing: quote.capitals ? "0.06em" : undefined,
  };
  const banded = quote.layout === "band" || quote.layout === "cover" || quote.layout === "poster";

  return (
    <article
      aria-labelledby="wq-title"
      style={{ ...vars, fontFamily: "var(--wq-body)" }}
      className="shadow-card overflow-hidden rounded-2xl border border-[var(--wq-line)] bg-[var(--wq-paper)] text-[var(--wq-ink)]"
    >
      <style>{fontFaces(quote.fonts)}</style>

      {quote.cover_url ? (
        // eslint-disable-next-line @next/next/no-img-element -- a signed, per-link image from our API
        <img src={quote.cover_url} alt="" className="aspect-[3/2] w-full object-cover" />
      ) : null}

      <header
        className={
          banded
            ? "space-y-2 bg-[var(--wq-head)] px-6 py-8 text-center text-[var(--wq-head-ink)]"
            : "space-y-2 px-6 pt-8 text-center"
        }
      >
        <p className="text-sm opacity-80">{quote.studio_name}</p>
        <h2 id="wq-title" className="text-3xl leading-tight font-semibold text-balance" style={heading}>
          {quote.couple ?? quote.title}
        </h2>
        {quote.dates ? <p className="text-sm tabular-nums">{quote.dates}</p> : null}
        {!banded ? <div className="mx-auto mt-4 h-px w-16 bg-[var(--wq-accent)]" aria-hidden /> : null}
      </header>

      <div className="space-y-8 px-6 py-8">
        {quote.greeting || quote.intro ? (
          <div className="space-y-2 text-sm leading-relaxed">
            {quote.greeting ? <p>{quote.greeting}</p> : null}
            {quote.intro ? <p className="whitespace-pre-line">{quote.intro}</p> : null}
          </div>
        ) : null}

        {(quote.programs ?? []).length ? (
          <section aria-labelledby="wq-programs" className="space-y-3">
            <h3 id="wq-programs" className="text-xl font-semibold" style={heading}>
              Your programs
            </h3>
            <ol className="space-y-3">
              {(quote.programs ?? []).map((p, n) => (
                <li
                  key={`${p.name}-${n}`}
                  className="space-y-1.5 rounded-xl border border-[var(--wq-line)] bg-[var(--wq-tint)] p-4"
                >
                  <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                    <p className="text-lg font-semibold" style={heading}>
                      {p.name}
                    </p>
                    {p.price ? <p className="text-sm tabular-nums">{p.price}</p> : null}
                  </div>
                  {p.when || p.venue ? (
                    <p className="text-sm text-[var(--wq-soft)]">
                      {[p.when, p.venue].filter(Boolean).join(" · ")}
                    </p>
                  ) : null}
                  {(p.services ?? []).length ? (
                    <ul className="list-inside list-disc text-sm">
                      {(p.services ?? []).map((s) => (
                        <li key={s}>{s}</li>
                      ))}
                    </ul>
                  ) : null}
                  {p.note ? <p className="text-sm text-[var(--wq-soft)]">{p.note}</p> : null}
                </li>
              ))}
            </ol>
          </section>
        ) : null}

        {(quote.flow ?? []).map((s, n) =>
          s.key === "heading" ? (
            <h3 key={n} className="text-xl font-semibold" style={heading}>
              {s.title}
            </h3>
          ) : s.key === "text" ? (
            <p key={n} className="text-sm leading-relaxed whitespace-pre-line">
              {s.title}
            </p>
          ) : s.key === "price" ? (
            <section key={n} aria-label={s.title || "Price"} className="space-y-2">
              {s.title ? (
                <h3 className="text-xl font-semibold" style={heading}>
                  {s.title}
                </h3>
              ) : null}
              <table className="w-full text-sm">
                <tbody>
                  {(quote.money ?? []).map((m) => (
                    <tr
                      key={m.label}
                      className={
                        m.total
                          ? "border-t-2 border-[var(--wq-accent)] text-base font-semibold"
                          : "border-t border-[var(--wq-line)]"
                      }
                    >
                      <td className="py-2 pr-4">{m.label}</td>
                      <td className="py-2 text-right tabular-nums">
                        {m.negative ? "− " : ""}
                        {m.amount}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {(quote.money_notes ?? []).map((t) => (
                <p key={t} className="text-caption text-[var(--wq-soft)]">
                  {t}
                </p>
              ))}
            </section>
          ) : (s.items ?? []).length ? (
            <section key={n} aria-label={s.title} className="space-y-2">
              <h3 className="text-xl font-semibold" style={heading}>
                {s.title}
                {s.suffix ? (
                  <span className="text-sm font-normal text-[var(--wq-soft)]"> {s.suffix}</span>
                ) : null}
              </h3>
              <ul className="space-y-1 text-sm">
                {(s.items ?? []).map((i) => (
                  <li key={i} className="border-l-2 border-[var(--wq-accent)] pl-3 whitespace-pre-line">
                    {i}
                  </li>
                ))}
              </ul>
            </section>
          ) : null,
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[var(--wq-head)] px-5 py-4 text-[var(--wq-head-ink)]">
          <span className="text-sm">Total</span>
          <span className="text-2xl font-semibold tabular-nums" style={heading}>
            {quote.total}
          </span>
        </div>
        <p className="text-sm text-[var(--wq-soft)]">
          {quote.valid_until ? `Valid until ${quote.valid_until}. ` : ""}
          <a
            className="text-[var(--wq-ink)] underline underline-offset-4"
            href={pdfUrl}
            target="_blank"
            rel="noopener noreferrer"
          >
            Read the PDF
          </a>
        </p>
      </div>
    </article>
  );
}
