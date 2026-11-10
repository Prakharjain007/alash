"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { useCan, type Capability } from "@/features/auth/me-context";
import { cn } from "@/lib/utils";

const ITEMS: { href: string; label: string; needs?: Capability }[] = [
  { href: "/settings/studio", label: "Studio profile", needs: "studio.manage" },
  { href: "/settings/plan", label: "Plan and AI credits", needs: "studio.manage" },
  { href: "/settings/drive", label: "Google Drive" },
  { href: "/settings/billing", label: "Billing and invoices", needs: "studio.manage" },
  { href: "/settings/portfolio", label: "Portfolio and referrals", needs: "studio.manage" },
  { href: "/settings/data", label: "Data and privacy" },
];

/** All settings in one place: a vertical list on wide screens, a scrolling row on phones. */
export default function SettingsLayout({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const can = useCan();
  const items = ITEMS.filter((i) => !i.needs || can(i.needs));
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[13rem_minmax(0,1fr)] lg:gap-10">
      <nav aria-label="Settings" className="min-w-0 lg:sticky lg:top-8 lg:self-start">
        <p className="text-ink-muted mb-2 hidden px-3 text-xs font-medium lg:block">Settings</p>
        <ul className="border-line -mx-4 flex [scrollbar-width:none] gap-1 overflow-x-auto border-b px-4 sm:mx-0 sm:px-0 lg:flex-col lg:border-0">
          {items.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "text-ink-soft hover:text-ink block border-b-2 border-transparent px-3 py-2.5 text-sm whitespace-nowrap lg:rounded-md lg:border-0 lg:py-2",
                    "lg:hover:bg-surface-sunken",
                    active &&
                      "border-oxblood text-ink lg:bg-surface font-medium lg:shadow-[inset_0_0_0_1px_var(--color-line)]",
                  )}
                >
                  {item.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <div className="max-w-form space-y-section min-w-0">{children}</div>
    </div>
  );
}
