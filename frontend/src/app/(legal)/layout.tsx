import Link from "next/link";
import type { ReactNode } from "react";

import { BrandLockup } from "@/components/layout/brand";
import { LegalLinks } from "@/components/layout/legal";
import { LEGAL } from "@/lib/legal";

/** Public policy pages: a light header, one readable column, and the policy links in the footer. */
export default function LegalLayout({ children }: { children: ReactNode }) {
  return (
    <div className="bg-paper flex min-h-dvh flex-col">
      <header className="border-line border-b">
        <div className="max-w-page mx-auto flex items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-10">
          <BrandLockup size="sm" href="/" />
          <Link
            href="/login"
            className="text-ink-soft hover:text-ink inline-flex min-h-11 items-center text-sm underline underline-offset-4"
          >
            Sign in
          </Link>
        </div>
      </header>
      <main id="main" tabIndex={-1} className="max-w-form mx-auto w-full flex-1 px-4 py-10 sm:px-6 lg:py-14">
        {children}
      </main>
      <footer className="border-line border-t">
        <div className="max-w-page text-ink-muted mx-auto flex flex-wrap items-center justify-between gap-4 px-4 py-6 text-sm sm:px-6 lg:px-10">
          <span>{LEGAL.entity}</span>
          <LegalLinks />
        </div>
      </footer>
    </div>
  );
}
