"use client";

import {
  CircleHelp,
  CalendarDays,
  Camera,
  ClipboardList,
  Contact,
  Images,
  Inbox,
  IndianRupee,
  LayoutDashboard,
  ListChecks,
  Mail,
  LoaderCircle,
  PackageCheck,
  Send,
  LogOut,
  Menu,
  Search,
  Settings,
  ShieldCheck,
  Sun,
  Users,
} from "lucide-react";
import Link, { useLinkStatus } from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type ReactNode } from "react";

import { BrandLockup } from "@/components/layout/brand";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { StudioAssistant } from "@/features/assistant/studio-assistant";
import { assistantEntryForPath, assistantEntryHref } from "@/features/assistant/entry";
import { useCan, useMe, type Capability } from "@/features/auth/me-context";
import { useStudio } from "@/features/studio-data";
import { StudioSwitcher } from "@/features/auth/studio-switcher";

import { StudioMark } from "./studio-mark";
import { ThemeToggle } from "./theme-toggle";
import { VerifyEmailBanner } from "@/features/auth/verify-email-banner";
import { UploadsBanner } from "@/features/media/uploads/uploads-banner";
import { SearchDialog, useSearchShortcut } from "@/features/search/search-dialog";
import { NotificationBell } from "@/features/crm/notification-bell";
import { api } from "@/lib/api/client";
import { cn } from "@/lib/utils";

type NavItem = {
  href: string;
  label: string;
  icon: typeof LayoutDashboard;
  needs?: Capability[];
  match?: string;
  /** Hidden in solo mode (a one-person studio) until the studio switches team tools on. */
  team?: boolean;
  /** One line shown on hover: what the page is for. */
  hint?: string;
};
type NavGroup = { label: string; items: NavItem[] };

/** Grouped by the studio's day: the weddings themselves, the people around them, and money. */
const GROUPS: NavGroup[] = [
  {
    label: "Weddings",
    items: [
      {
        href: "/dashboard",
        label: "Dashboard",
        hint: "Your studio at a glance: money, upcoming weddings and what needs doing next",
        icon: LayoutDashboard,
      },
      {
        href: "/today",
        label: "Today",
        hint: "Today's functions, crew, payments due and follow-ups, in one list",
        icon: Sun,
      },
      {
        href: "/bookings",
        label: "Bookings",
        hint: "Every wedding you've quoted or booked. Open one to see its functions, money and photos",
        icon: ClipboardList,
      },
      {
        href: "/calendar",
        label: "Calendar",
        hint: "Weddings and functions by date. Click a day to see who is busy",
        icon: CalendarDays,
      },
      {
        href: "/galleries",
        label: "Galleries",
        hint: "Photo galleries for families to pick their album and for guests to find their photos",
        icon: Images,
        needs: ["media.manage"],
      },
      {
        href: "/invitations",
        label: "Invitations",
        hint: "Make a digital wedding invitation, share it on WhatsApp and collect RSVPs",
        icon: Mail,
      },
      {
        href: "/tasks",
        label: "Tasks",
        hint: "Follow-ups and to-dos. Tick one off when it's done",
        icon: ListChecks,
        needs: ["clients.read"],
      },
      {
        href: "/deliverables",
        label: "Deliverables",
        hint: "Albums, videos and edits you owe each family, and how far along each is",
        icon: PackageCheck,
      },
      {
        href: "/shares",
        label: "Shares",
        hint: "Send any files (raw, edits, videos, documents) with a link that expires",
        icon: Send,
        needs: ["media.manage"],
      },
    ],
  },
  {
    label: "People",
    items: [
      {
        href: "/clients",
        label: "Clients",
        hint: "Families you shoot for, with their bookings and account book",
        icon: Contact,
        needs: ["clients.read"],
      },
      {
        href: "/leads",
        label: "Leads",
        hint: "New enquiries. Turn one into a booking when they say yes",
        icon: Inbox,
        needs: ["clients.read"],
      },
      {
        href: "/crew",
        label: "Crew",
        hint: "Your photographers and videographers, their rates and who is free when",
        icon: Camera,
        needs: ["crew.read"],
        team: true,
      },
      {
        href: "/team",
        label: "Team",
        hint: "People who can sign in to your studio, and what each can do",
        icon: Users,
        team: true,
      },
    ],
  },
  {
    label: "Money",
    items: [
      {
        href: "/billing",
        label: "Billing",
        hint: "Quotations, invoices, payments, expenses and reports",
        icon: IndianRupee,
        needs: ["finance.read"],
      },
    ],
  },
];

function NavigationPending() {
  const { pending } = useLinkStatus();
  return pending ? (
    <LoaderCircle aria-hidden className="ml-auto size-4 shrink-0 motion-safe:animate-spin" />
  ) : null;
}

function NavLink({ item, onNavigate }: { item: NavItem; onNavigate?: () => void }) {
  const pathname = usePathname();
  const base = item.match ?? item.href;
  const active = pathname === base || pathname.startsWith(`${base}/`);
  const Icon = item.icon;
  const link = (
    <Link
      href={item.href}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      className={cn(
        "group/nav text-paper/80 hover:text-paper relative flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm transition-colors duration-150 hover:bg-white/8 md:min-h-9",
        active &&
          "text-paper before:bg-champagne bg-linear-to-r from-white/18 to-white/6 font-semibold ring-1 ring-white/10 ring-inset before:absolute before:inset-y-2 before:-left-3 before:w-1 before:rounded-r",
      )}
    >
      <Icon
        className={cn(
          "size-4 shrink-0 transition-colors",
          active ? "text-champagne" : "group-hover/nav:text-champagne-light",
        )}
        aria-hidden
      />
      {item.label}
      <NavigationPending />
    </Link>
  );
  if (!item.hint) return link;
  return (
    <Tooltip>
      <TooltipTrigger render={link} />
      <TooltipContent side="right" sideOffset={14} className="max-w-60">
        {item.hint}
      </TooltipContent>
    </Tooltip>
  );
}

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const can = useCan();
  const me = useMe();
  const solo = useStudio().data?.solo_mode ?? false;
  const groups = GROUPS.map((g) => ({
    ...g,
    items: g.items.filter((i) => (i.needs ?? []).every(can) && !(solo && i.team)),
  })).filter((g) => g.items.length > 0);
  return (
    <nav aria-label="Main" className="space-y-4">
      {groups.map((group) => (
        <div key={group.label}>
          <p className="text-champagne-light px-3 pb-1 text-xs font-semibold">{group.label}</p>
          <div className="flex flex-col gap-0.5">
            {group.items.map((item) => (
              <NavLink key={item.href} item={item} onNavigate={onNavigate} />
            ))}
          </div>
        </div>
      ))}
      {me.user.is_superadmin ? (
        <NavLink
          item={{ href: "/admin", label: "Platform admin", icon: ShieldCheck }}
          onNavigate={onNavigate}
        />
      ) : null}
    </nav>
  );
}

function SidebarBody({ onNavigate, onSearch }: { onNavigate?: () => void; onSearch?: () => void }) {
  const me = useMe();
  const router = useRouter();
  const [leaving, setLeaving] = useState(false);

  async function signOut() {
    setLeaving(true);
    await api.POST("/api/v1/auth/logout");
    router.replace("/login");
    router.refresh();
  }

  const help: NavItem = {
    href: "/help",
    label: "Help & FAQ",
    hint: "Answers about every part of the app, or ask the Studio Slate team",
    icon: CircleHelp,
    match: "/help",
  };
  const settings: NavItem = {
    href: "/settings",
    label: "Settings",
    icon: Settings,
    match: "/settings",
  };

  return (
    // Header and navigation scroll; Settings, Sign out and the Slate lockup stay pinned at the foot.
    <div className="flex h-full min-h-0 flex-col">
      <div className="scroll-on-dark flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-3 pt-4 pb-3">
        <div className={cn("flex items-start justify-between gap-2 pl-1", onNavigate && "pr-12")}>
          <Link
            href="/dashboard"
            onClick={onNavigate}
            aria-label={`${me.active_studio?.name ?? "Studio"} dashboard`}
            className="group -m-1 flex min-w-0 flex-1 items-start gap-2 rounded-lg p-1 hover:bg-white/6"
          >
            <StudioMark name={me.active_studio?.name ?? ""} />
            <span className="min-w-0 flex-1">
              {/* Long names wrap to two lines; the tooltip shows the whole name. */}
              <span
                title={me.active_studio?.name}
                className="text-paper font-display line-clamp-2 block text-xl leading-6 font-semibold break-words group-hover:underline group-hover:underline-offset-4"
              >
                {me.active_studio?.name}
              </span>
              <span
                title={me.user.full_name ?? me.user.email ?? me.user.phone ?? undefined}
                className="text-paper/70 mt-1 block truncate text-xs"
              >
                {me.user.full_name ?? me.user.email ?? me.user.phone}
              </span>
              <span className="text-champagne-light block text-xs capitalize">{me.active_studio?.role}</span>
            </span>
          </Link>
          {onNavigate ? null : (
            <NotificationBell className="text-paper hover:text-paper -mt-1 hover:bg-white/10" />
          )}
        </div>
        <StudioSwitcher />
        {onSearch ? (
          <Button
            variant="ghost"
            onClick={onSearch}
            aria-keyshortcuts="Control+K Meta+K"
            className="text-paper hover:text-paper justify-start border border-white/20 bg-white/8 px-3 hover:bg-white/15"
          >
            <Search aria-hidden />
            Search
            <kbd aria-hidden className="text-paper/75 ml-auto font-sans text-xs">
              Ctrl K
            </kbd>
          </Button>
        ) : null}
        <NavLinks onNavigate={onNavigate} />
      </div>
      <div className="flex shrink-0 flex-col gap-0.5 border-t border-white/10 px-3 pt-3 pb-4">
        <NavLink item={help} onNavigate={onNavigate} />
        <NavLink item={settings} onNavigate={onNavigate} />
        <ThemeToggle />
        <button
          type="button"
          onClick={signOut}
          disabled={leaving}
          className="text-paper/80 hover:text-paper flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-sm hover:bg-white/8 md:min-h-9"
        >
          <LogOut className="size-4" aria-hidden />
          {leaving ? "Signing out…" : "Sign out"}
        </button>
        <BrandLockup onDark size="sm" className="mt-3 px-3 opacity-80" />
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const me = useMe();
  const pathname = usePathname();
  const assistantPage = pathname === "/assistant";
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [searching, setSearching] = useState(false);
  const openSearch = useCallback(() => setSearching(true), []);
  useSearchShortcut(openSearch);
  useEffect(() => {
    if (!me.active_studio) return;
    function openAssistant(event: KeyboardEvent) {
      if (
        event.defaultPrevented ||
        event.isComposing ||
        event.repeat ||
        event.code !== "KeyA" ||
        !event.altKey ||
        !event.shiftKey ||
        event.ctrlKey ||
        event.metaKey
      )
        return;
      event.preventDefault();
      if (assistantPage) {
        document.querySelector<HTMLTextAreaElement>("[data-assistant-composer]")?.focus();
      } else {
        router.push(assistantEntryHref(assistantEntryForPath(pathname)));
      }
    }
    document.addEventListener("keydown", openAssistant);
    return () => document.removeEventListener("keydown", openAssistant);
  }, [assistantPage, me.active_studio, pathname, router]);
  return (
    <div className="bg-workspace min-h-dvh md:grid md:grid-cols-[15rem_1fr]">
      <SearchDialog open={searching} onOpenChange={setSearching} />
      <aside className="bg-sidebar sticky top-0 hidden h-dvh md:block">
        <SidebarBody onSearch={openSearch} />
      </aside>
      {!assistantPage && (
        <div
          data-dark-nav
          className="bg-sidebar shadow-raised sticky top-0 z-30 flex items-center justify-between gap-3 px-4 py-2 md:hidden"
        >
          <BrandLockup onDark size="sm" href="/dashboard" />
          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              size="icon"
              className="text-paper hover:text-paper hover:bg-white/10"
              aria-label="Search"
              aria-keyshortcuts="Control+K Meta+K"
              onClick={openSearch}
            >
              <Search aria-hidden />
            </Button>
            <NotificationBell className="text-paper hover:text-paper hover:bg-white/10" />
            <Sheet open={open} onOpenChange={setOpen}>
              <SheetTrigger
                render={
                  <Button
                    variant="ghost"
                    size="icon"
                    className="text-paper hover:bg-white/10"
                    aria-label="Open menu"
                  />
                }
              >
                <Menu className="size-5" />
              </SheetTrigger>
              <SheetContent
                data-dark-nav
                side="left"
                className="bg-sidebar text-paper w-72 max-w-[85vw] border-none p-0"
              >
                <SheetTitle className="sr-only">Menu</SheetTitle>
                <SidebarBody onNavigate={() => setOpen(false)} />
              </SheetContent>
            </Sheet>
          </div>
        </div>
      )}
      <main
        id="main"
        tabIndex={-1}
        className={
          assistantPage
            ? "w-full min-w-0"
            : "max-w-page mx-auto w-full min-w-0 px-4 py-6 sm:px-6 lg:px-10 lg:py-8"
        }
      >
        {/* Notices sit above the page with a gap; the wrapper vanishes when none is showing. */}
        {!assistantPage && (
          <div className="mb-6 space-y-3 empty:hidden">
            <VerifyEmailBanner />
            <UploadsBanner />
          </div>
        )}
        {children}
      </main>
      {me.active_studio && !assistantPage ? (
        <StudioAssistant key={me.active_studio.id} identity={[me.user.id, me.active_studio.id].join("/")} />
      ) : null}
    </div>
  );
}
