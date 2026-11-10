"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";

import { cn } from "@/lib/utils";

export type SubNavItem = {
  href: string;
  label: string;
  /** "exact" matches the path only; "prefix" (default) also matches child routes; "query" compares ?tab=. */
  match?: "exact" | "prefix" | "query";
};

/**
 * Section navigation under a page header: billing tabs, settings pages, booking tabs.
 * Links, not client-side tabs, so each view has a URL and works with back/forward.
 */
export function SubNav({
  items,
  label,
  className,
}: {
  items: SubNavItem[];
  label: string;
  className?: string;
}) {
  const pathname = usePathname();
  const params = useSearchParams();

  function isActive(item: SubNavItem, index: number): boolean {
    const [path, query] = item.href.split("?");
    if (item.match === "query") {
      const want = new URLSearchParams(query).get("tab");
      const have = params.get("tab");
      return pathname === path && (have === want || (have === null && index === 0));
    }
    if (item.match === "exact") return pathname === path;
    return pathname === path || pathname.startsWith(`${path}/`);
  }

  return (
    <nav aria-label={label} className={cn("border-line -mx-4 border-b px-4 sm:mx-0 sm:px-0", className)}>
      <ul className="flex [scrollbar-width:none] gap-1 overflow-x-auto">
        {items.map((item, i) => {
          const active = isActive(item, i);
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                scroll={item.match !== "query"}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "text-ink-soft hover:text-ink -mb-px block border-b-2 border-transparent px-3 py-2.5 text-sm font-medium whitespace-nowrap",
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
