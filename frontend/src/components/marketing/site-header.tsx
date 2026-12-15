"use client";

import { ChevronDown, Menu } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { SlateGlyph } from "@/components/layout/brand";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { CTA, FEATURES, NAV } from "@/features/marketing/site";
import { PRODUCT_NAME } from "@/lib/brand";
import { cn } from "@/lib/utils";

const linkBase = "rounded-full px-3.5 py-2 text-sm transition-colors";

/** The marketing logo always returns to the product home page, never to sign-in. */
function HomeLogo() {
  return (
    <Link href="/" aria-label={`${PRODUCT_NAME} home`} className="flex items-center gap-2.5 rounded-full">
      <SlateGlyph className="text-accent size-7" />
      <span className="font-display text-fg text-lg leading-none font-semibold whitespace-nowrap sm:text-2xl">
        {PRODUCT_NAME}
      </span>
    </Link>
  );
}

/** Site navigation and account entry points. */
export function SiteHeader() {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const isActive = (href: string) => path === href || path.startsWith(`${href}/`);

  return (
    <header className="border-canvas-line bg-canvas fixed inset-x-0 top-0 z-40 border-b px-3 sm:px-6">
      <div className="max-w-page mx-auto flex min-h-16 items-center justify-between gap-2 sm:gap-4">
        <HomeLogo />

        <nav aria-label="Main" className="hidden items-center gap-0.5 xl:flex">
          {NAV.map((n) =>
            n.href === "/features" ? (
              <div key={n.href} className="group relative">
                <Link
                  href={n.href}
                  aria-current={isActive(n.href) ? "page" : undefined}
                  className={cn(
                    linkBase,
                    "inline-flex items-center gap-1",
                    isActive(n.href) ? "text-fg bg-fg/10" : "text-fg-soft hover:text-fg",
                  )}
                >
                  {n.label}
                  <ChevronDown
                    aria-hidden
                    className="size-4 transition-transform group-focus-within:rotate-180 group-hover:rotate-180"
                  />
                </Link>
                {/* Opens on hover or keyboard focus; the link itself goes to /features. */}
                <div className="invisible absolute top-full left-0 pt-3 opacity-0 transition-[opacity,visibility] duration-150 group-focus-within:visible group-focus-within:opacity-100 group-hover:visible group-hover:opacity-100">
                  <ul className="border-canvas-line bg-canvas-high shadow-overlay w-[26rem] rounded-xl border p-2">
                    {FEATURES.map((f) => (
                      <li key={f.slug}>
                        <Link
                          href={f.href}
                          className="hover:bg-fg/[0.06] focus-visible:bg-fg/[0.06] flex items-start gap-3 rounded-xl px-3 py-2.5"
                        >
                          <span className="bg-accent text-canvas mt-0.5 grid size-9 shrink-0 place-items-center rounded-lg">
                            <f.icon aria-hidden className="size-4" />
                          </span>
                          <span>
                            <span className="text-fg block text-sm font-medium">{f.name}</span>
                            <span className="text-fg-soft mt-0.5 block text-xs leading-5">{f.line}</span>
                          </span>
                        </Link>
                      </li>
                    ))}
                    <li className="border-canvas-line mt-1 border-t pt-1">
                      <Link
                        href="/features"
                        className="text-accent hover:bg-fg/[0.06] block rounded-xl px-3 py-2.5 text-sm font-medium"
                      >
                        See every feature
                      </Link>
                    </li>
                  </ul>
                </div>
              </div>
            ) : (
              <Link
                key={n.href}
                href={n.href}
                aria-current={isActive(n.href) ? "page" : undefined}
                className={cn(linkBase, isActive(n.href) ? "text-fg bg-fg/10" : "text-fg-soft hover:text-fg")}
              >
                {n.label}
              </Link>
            ),
          )}
        </nav>

        <div className="flex items-center gap-1.5">
          <ThemeToggle iconOnly className="text-fg-soft hover:text-fg hover:bg-fg/10" />
          <Link
            href={CTA.signIn.href}
            className={cn(linkBase, "text-fg-soft hover:text-fg hidden sm:inline-flex")}
          >
            {CTA.signIn.label}
          </Link>
          <Link
            href={CTA.trial.href}
            className="bg-accent text-canvas hover:bg-accent-hover inline-flex h-11 items-center rounded-lg px-3 text-sm font-semibold whitespace-nowrap transition-colors sm:px-5"
          >
            {CTA.trial.label}
          </Link>
          <Sheet open={open} onOpenChange={setOpen}>
            <SheetTrigger
              aria-label="Open menu"
              className="text-fg hover:bg-fg/10 grid size-11 place-items-center rounded-full xl:hidden"
            >
              <Menu aria-hidden className="size-5" />
            </SheetTrigger>
            <SheetContent side="right" className="bg-canvas text-fg border-canvas-line w-80 max-w-[85vw] p-6">
              <SheetTitle className="sr-only">Menu</SheetTitle>
              <nav aria-label="Mobile" className="mt-6 flex flex-col gap-1" onClick={() => setOpen(false)}>
                <Link
                  href="/"
                  className="text-fg hover:bg-fg/10 flex min-h-11 items-center rounded-lg px-3 text-sm"
                >
                  Home
                </Link>
                {NAV.map((n) => (
                  <Link
                    key={n.href}
                    href={n.href}
                    className="text-fg hover:bg-fg/10 flex min-h-11 items-center rounded-lg px-3 text-sm"
                  >
                    {n.label}
                  </Link>
                ))}
                <span className="border-canvas-line my-3 border-t" />
                <p className="text-fg-muted px-3 pb-1 text-xs">Features</p>
                {FEATURES.map((f) => (
                  <Link
                    key={f.slug}
                    href={f.href}
                    className="text-fg-soft hover:text-fg hover:bg-fg/10 flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm"
                  >
                    <f.icon aria-hidden className="text-accent size-4" />
                    {f.name}
                  </Link>
                ))}
                <span className="border-canvas-line my-3 border-t" />
                <Link
                  href={CTA.signIn.href}
                  className="text-fg hover:bg-fg/10 flex min-h-11 items-center rounded-lg px-3 text-sm"
                >
                  {CTA.signIn.label}
                </Link>
              </nav>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </header>
  );
}
