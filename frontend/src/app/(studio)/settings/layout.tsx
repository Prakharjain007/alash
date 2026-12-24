"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useCan, type Capability } from "@/features/auth/me-context";
import { cn } from "@/lib/utils";

/** `hint`: one line on what the setting is for, shown on hover or focus (the overview page shows it too). */
const ITEMS: { href: string; label: string; hint?: string; needs?: Capability }[] = [
  { href: "/settings", label: "All settings" },
  {
    href: "/settings/studio",
    label: "Studio details",
    hint: "Your name, logo, contacts and region, filled in once for quotes, invoices, galleries and your website.",
    needs: "studio.manage",
  },
  {
    href: "/settings/page",
    label: "Studio website",
    hint: "Your public one-page site where new couples see your work and send an enquiry.",
  },
  {
    href: "/settings/plan",
    label: "Plan and Spotlight credits",
    hint: "Your plan and trial, and the credits that turn on Spotlight for a wedding.",
    needs: "studio.manage",
  },
  {
    href: "/settings/availability",
    label: "Booking capacity",
    hint: "How many functions you take in a day, and the dates you are closed.",
    needs: "bookings.write",
  },
  {
    href: "/settings/drive",
    label: "Google Drive",
    hint: "Where your original photos are saved. Studio Slate keeps only web copies.",
  },
  {
    href: "/settings/gallery",
    label: "New gallery setup",
    hint: "What every new gallery starts with: access, downloads and selection buttons. Each gallery can change it.",
    needs: "studio.manage",
  },
  {
    href: "/settings/guest-page",
    label: "Spotlight page",
    hint: "How the page guests open from the QR poster looks while they find their photos.",
    needs: "media.manage",
  },
  {
    href: "/settings/packages",
    label: "Packages",
    hint: "Ready-made packages that fill in a booking and its first quotation.",
    needs: "studio.manage",
  },
  {
    href: "/settings/services",
    label: "Services and rates",
    hint: "Each service, deliverable and add-on with your cost and usual price. Quotations suggest them and show your margin.",
    needs: "studio.manage",
  },
  {
    href: "/settings/billing",
    label: "Quotes and invoices",
    hint: "Letterheads, GST, numbering, UPI, payment terms and the billing passcode.",
    needs: "studio.manage",
  },
  {
    href: "/settings/messages",
    label: "Message wording",
    hint: "The wording of the WhatsApp messages drafted for bookings, crew, payments and galleries.",
  },
  {
    href: "/settings/import",
    label: "Import from a spreadsheet",
    hint: "Bring clients, bookings and payments from Excel or Google Sheets without retyping.",
    needs: "clients.write",
  },
  {
    href: "/settings/data",
    label: "Data and privacy",
    hint: "Download your data, or delete your account or studio.",
  },
];

/** All settings in one place: a vertical list on wide screens, wrapping links on phones. */
export default function SettingsLayout({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const can = useCan();
  const items = ITEMS.filter((i) => !i.needs || can(i.needs));
  // The settings home is itself the list of every setting, so it needs no side list.
  if (pathname === "/settings") return <div className="max-w-detail space-y-section min-w-0">{children}</div>;
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[13rem_minmax(0,1fr)] lg:gap-10">
      <nav aria-label="Settings" className="min-w-0 lg:sticky lg:top-8 lg:self-start">
        <p className="text-ink-muted mb-2 hidden px-3 text-xs font-medium lg:block">Settings</p>
        <ul className="border-line -mx-4 flex flex-wrap gap-1 border-b px-4 sm:mx-0 sm:px-0 lg:flex-col lg:border-0">
          {items.map((item) => {
            const active =
              item.href === "/settings"
                ? pathname === item.href
                : pathname === item.href || pathname.startsWith(`${item.href}/`);
            const link = (
              <Link
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "text-ink-soft hover:text-ink flex min-h-11 items-center border-b-2 border-transparent px-3 text-sm whitespace-nowrap lg:min-h-9 lg:rounded-md lg:border-0",
                  "lg:hover:bg-surface-sunken",
                  active &&
                    "border-oxblood text-ink lg:bg-surface font-medium lg:shadow-[inset_0_0_0_1px_var(--c-line)]",
                )}
              >
                {item.label}
              </Link>
            );
            return (
              <li key={item.href}>
                {item.hint ? (
                  <Tooltip>
                    <TooltipTrigger render={link} />
                    <TooltipContent side="right" sideOffset={10} className="max-w-64">
                      {item.hint}
                    </TooltipContent>
                  </Tooltip>
                ) : (
                  link
                )}
              </li>
            );
          })}
        </ul>
      </nav>
      {/* the Spotlight page editor sits beside its phone preview, so it gets the detail width */}
      <div
        className={cn(
          "space-y-section min-w-0",
          pathname.startsWith("/settings/guest-page") ? "max-w-detail" : "max-w-form",
        )}
      >
        {children}
      </div>
    </div>
  );
}
