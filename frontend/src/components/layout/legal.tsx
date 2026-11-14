import Link from "next/link";
import type { ReactNode } from "react";

import { LEGAL, LEGAL_PAGES } from "@/lib/legal";
import { cn } from "@/lib/utils";

/** Footer links to the policy pages. Inherits colour from the surrounding text. */
export function LegalLinks({ className }: { className?: string }) {
  return (
    <nav aria-label="Policies" className={cn("flex flex-wrap items-center gap-x-4 gap-y-1", className)}>
      {LEGAL_PAGES.map((p) => (
        <Link key={p.href} href={p.href} className="hover:text-ink underline-offset-4 hover:underline">
          {p.label}
        </Link>
      ))}
    </nav>
  );
}

/** A policy page: title, effective date and readable long-form text. */
export function LegalDoc({
  title,
  intro,
  children,
}: {
  title: string;
  intro: ReactNode;
  children: ReactNode;
}) {
  return (
    <article className="space-y-8">
      <header className="space-y-2">
        <h1 className="text-ink text-title font-semibold">{title}</h1>
        <p className="text-ink-muted text-caption">Effective {LEGAL.effective}</p>
        <p className="text-ink-soft text-base leading-relaxed">{intro}</p>
      </header>
      <div className="text-ink-soft space-y-8 text-sm leading-relaxed sm:text-base">{children}</div>
    </article>
  );
}

/** One section of a policy. */
export function LegalSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-ink text-section font-semibold">{title}</h2>
      {children}
    </section>
  );
}

/** A plain bulleted list inside a policy section. */
export function LegalList({ items }: { items: ReactNode[] }) {
  return (
    <ul className="list-disc space-y-2 pl-5">
      {items.map((item, i) => (
        <li key={i}>{item}</li>
      ))}
    </ul>
  );
}
