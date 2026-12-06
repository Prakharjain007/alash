"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";

import { cn } from "@/lib/utils";

export type SubNavItem = {
  href: string;
  label: string;
  /** "exact" matches the path only; "prefix" (default) also matches child routes; "query" compares ?tab=. */
  match?: "exact" | "prefix" | "query";
  active?: boolean;
};

/**
 * Section navigation under a page header: billing tabs, settings pages, booking tabs.
 * Links, not client-side tabs, so each view has a URL and works with back/forward.
 */
export function SubNav({
  items,
  label,
  className,
  prominent = false,
}: {
  items: SubNavItem[];
  label: string;
  className?: string;
  /** A bolder bar for a record's main sections (the booking page): filled pill on the active tab. */
  prominent?: boolean;
}) {
  const pathname = usePathname();
  const params = useSearchParams();

  function isActive(item: SubNavItem, index: number): boolean {
    if (item.active !== undefined) return item.active;
    const [path, query] = item.href.split("?");
    if (item.match === "query") {
      const want = new URLSearchParams(query).get("tab");
      const have = params.get("tab");
      return pathname === path && (have === want || (have === null && index === 0));
    }
    if (item.match === "exact") return pathname === path;
    return pathname === path || pathname.startsWith(`${path}/`);
  }

  if (prominent)
    return (
      <nav
        aria-label={label}
        className={cn("bg-surface border-line rounded-xl border p-1.5", className)}
      >
        <ul className="flex flex-wrap gap-1">
          {items.map((item, i) => {
            const active = isActive(item, i);
            return (
              <li key={item.href} className="shrink-0">
                <Link
                  href={item.href}
                  scroll={item.match !== "query"}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "flex min-h-11 items-center rounded-lg px-3 text-sm font-semibold whitespace-nowrap transition-colors",
                    active ? "bg-oxblood text-paper" : "text-ink-soft hover:bg-surface-sunken hover:text-ink",
                  )}
                >
                  {item.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    );

  return (
    <nav aria-label={label} className={cn("border-line -mx-4 border-b px-4 sm:mx-0 sm:px-0", className)}>
      <ul className="flex flex-wrap gap-x-1 gap-y-0.5">
        {items.map((item, i) => {
          const active = isActive(item, i);
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                scroll={item.match !== "query"}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "text-ink-soft hover:text-ink -mb-px flex min-h-11 items-center border-b-2 border-transparent px-3 text-sm font-medium",
                  active && "border-oxblood text-ink",
                )}
              >
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
