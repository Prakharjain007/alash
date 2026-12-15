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
  PackageCheck,
  Send,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings,
  ShieldCheck,
  Sun,
  Users,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  useSyncExternalStore,
  type MouseEvent,
  type ReactNode,
} from "react";

import { BrandLockup, SlateGlyph } from "@/components/layout/brand";
import { RouteSkeleton } from "@/components/layout/route-skeleton";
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
import { PriorityBanner } from "@/features/crm/priority-banner";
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

/**
 * Sidebar navigation moves at once: the clicked item turns active and the page area shows a skeleton
 * until the new page arrives, instead of the old page waiting behind a spinner.
 */
const InstantNav = createContext<{ path: string; go: (href: string) => void }>({
  path: "",
  go: () => {},
});

/** True inside the desktop sidebar while it is collapsed to an icon rail. */
const Compact = createContext(false);

const COLLAPSE_KEY = "slate.sidebar.collapsed";
const collapseListeners = new Set<() => void>();
function subscribeCollapse(listener: () => void) {
  collapseListeners.add(listener);
  return () => collapseListeners.delete(listener);
}
/** The collapsed rail is a per-browser choice, kept in localStorage; the server always renders it open. */
function useSidebarCollapsed(): [boolean, () => void] {
  const collapsed = useSyncExternalStore(
    subscribeCollapse,
    () => localStorage.getItem(COLLAPSE_KEY) === "1",
    () => false,
  );
  const toggle = useCallback(() => {
    localStorage.setItem(COLLAPSE_KEY, collapsed ? "0" : "1");
    collapseListeners.forEach((l) => l());
  }, [collapsed]);
  return [collapsed, toggle];
}

/** In the collapsed rail every icon says what it is in a tooltip. */
function RailTip({ label, children }: { label: ReactNode; children: React.ReactElement }) {
  return (
    <Tooltip>
      <TooltipTrigger render={children} />
      <TooltipContent side="right" sideOffset={14} className="max-w-60">
        {label}
      </TooltipContent>
    </Tooltip>
  );
}

function plainClick(event: MouseEvent) {
  return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
}

function NavLink({ item, onNavigate }: { item: NavItem; onNavigate?: () => void }) {
  const { path: pathname, go } = useContext(InstantNav);
  const compact = useContext(Compact);
  const base = item.match ?? item.href;
  const active = pathname === base || pathname.startsWith(`${base}/`);
  const Icon = item.icon;
  const link = (
    <Link
      href={item.href}
      // Prefetch the whole page, not just its loading.tsx: the pages are thin client shells, and
      // with the page already in hand React skips the skeleton and its ~300ms reveal throttle.
      prefetch
      onClick={(event) => {
        if (plainClick(event)) go(item.href);
        onNavigate?.();
      }}
      aria-current={active ? "page" : undefined}
      className={cn(
        "group/nav text-paper/80 hover:text-paper relative flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm transition-colors duration-150 hover:bg-white/8 md:min-h-9",
        compact && "justify-center px-0",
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
      <span className={cn(compact && "sr-only")}>{item.label}</span>
    </Link>
  );
  if (compact) return <RailTip label={item.label}>{link}</RailTip>;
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
  const compact = useContext(Compact);
  const solo = useStudio().data?.solo_mode ?? false;
  const groups = GROUPS.map((g) => ({
    ...g,
    items: g.items.filter((i) => (i.needs ?? []).every(can) && !(solo && i.team)),
  })).filter((g) => g.items.length > 0);
  return (
    <nav aria-label="Main" className="space-y-4">
      {groups.map((group) => (
        <div key={group.label}>
          {compact ? (
            <p className="sr-only">{group.label}</p>
          ) : (
            <p className="text-champagne-light px-3 pb-1 text-xs font-semibold">{group.label}</p>
          )}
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

function SidebarBody({
  onNavigate,
  onSearch,
  collapse,
}: {
  onNavigate?: () => void;
  onSearch?: () => void;
  /** Desktop only: the rail state and its toggle. */
  collapse?: { collapsed: boolean; toggle: () => void };
}) {
  const me = useMe();
  const compact = collapse?.collapsed ?? false;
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
    // The top (Studio Slate, studio, switcher, Search) and the foot (Help, Settings, Sign out) stay put;
    // only the menu between them scrolls.
    <Compact.Provider value={compact}>
      <div className="flex h-full min-h-0 flex-col">
        {compact ? (
          <div className="flex shrink-0 flex-col items-center gap-3 px-2 pt-4 pb-3">
            <RailTip label="Studio Slate">
              <Link
                href="/dashboard"
                aria-label="Studio Slate dashboard"
                className="text-champagne rounded-lg p-1 hover:bg-white/8"
              >
                <SlateGlyph className="size-7" />
              </Link>
            </RailTip>
            <RailTip label={me.active_studio?.name ?? "Studio"}>
              <Link
                href="/dashboard"
                aria-label={`${me.active_studio?.name ?? "Studio"} dashboard`}
                className="rounded-lg p-1 hover:bg-white/8"
              >
                <StudioMark name={me.active_studio?.name ?? ""} />
              </Link>
            </RailTip>
            <NotificationBell className="text-paper hover:text-paper hover:bg-white/10" />
            {onSearch ? (
              <RailTip label="Search (Ctrl K)">
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={onSearch}
                  aria-label="Search"
                  aria-keyshortcuts="Control+K Meta+K"
                  className="text-paper hover:text-paper border border-white/20 bg-white/8 hover:bg-white/15"
                >
                  <Search aria-hidden />
                </Button>
              </RailTip>
            ) : null}
          </div>
        ) : (
          <div className="flex shrink-0 flex-col gap-4 px-3 pt-4 pb-3">
            <BrandLockup
              onDark
              href="/dashboard"
              className={cn("border-champagne/30 -mx-3 border-b px-4 pb-3", onNavigate && "pr-14")}
            />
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
                  <span className="text-champagne-light block text-xs capitalize">
                    {me.active_studio?.role}
                  </span>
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
          </div>
        )}
        <div className={cn("scroll-on-dark min-h-0 flex-1 overflow-y-auto pb-3", compact ? "px-2" : "px-3")}>
          <NavLinks onNavigate={onNavigate} />
        </div>
        <div
          className={cn(
            "flex shrink-0 flex-col gap-0.5 border-t border-white/10 pt-3 pb-4",
            compact ? "px-2" : "px-3",
          )}
        >
          <NavLink item={help} onNavigate={onNavigate} />
          <NavLink item={settings} onNavigate={onNavigate} />
          <ThemeToggle compact={compact} />
          {(() => {
            const out = (
              <button
                type="button"
                onClick={signOut}
                disabled={leaving}
                aria-label={compact ? "Sign out" : undefined}
                className={cn(
                  "text-paper/80 hover:text-paper flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-sm hover:bg-white/8 md:min-h-9",
                  compact && "justify-center px-0",
                )}
              >
                <LogOut className="size-4" aria-hidden />
                {compact ? null : leaving ? "Signing out…" : "Sign out"}
              </button>
            );
            return compact ? <RailTip label="Sign out">{out}</RailTip> : out;
          })()}
          {collapse ? (
            <RailTip label={compact ? "Expand the sidebar" : "Collapse the sidebar"}>
              <button
                type="button"
                onClick={collapse.toggle}
                aria-label={compact ? "Expand the sidebar" : "Collapse the sidebar"}
                aria-expanded={!compact}
                className={cn(
                  "text-paper/80 hover:text-paper flex min-h-9 w-full items-center gap-3 rounded-lg px-3 text-sm hover:bg-white/8",
                  compact && "justify-center px-0",
                )}
              >
                {compact ? (
                  <PanelLeftOpen className="size-4" aria-hidden />
                ) : (
                  <PanelLeftClose className="size-4" aria-hidden />
                )}
                {compact ? null : "Collapse"}
              </button>
            </RailTip>
          ) : null}
        </div>
      </div>
    </Compact.Provider>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const me = useMe();
  const pathname = usePathname();
  const assistantPage = pathname === "/assistant";
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [searching, setSearching] = useState(false);
  const [collapsed, toggleCollapsed] = useSidebarCollapsed();
  // Where a sidebar click is heading; cleared as soon as the URL changes (React's "adjust state on
  // prop change" pattern, so no effect and no flash of the old page).
  const [heading, setHeading] = useState<string | null>(null);
  const [seenPath, setSeenPath] = useState(pathname);
  if (seenPath !== pathname) {
    setSeenPath(pathname);
    setHeading(null);
  }
  const go = useCallback((href: string) => setHeading(href === pathname ? null : href), [pathname]);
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
    <InstantNav.Provider value={{ path: heading ?? pathname, go }}>
      <div
        className={cn(
          "bg-workspace min-h-dvh md:grid",
          collapsed ? "md:grid-cols-[4.5rem_1fr]" : "md:grid-cols-[15rem_1fr]",
        )}
      >
        <SearchDialog open={searching} onOpenChange={setSearching} />
        <aside className="bg-sidebar sticky top-0 hidden h-dvh md:block">
          <SidebarBody onSearch={openSearch} collapse={{ collapsed, toggle: toggleCollapsed }} />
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
              <PriorityBanner />
            </div>
          )}
          {heading ? <RouteSkeleton /> : children}
        </main>
        {me.active_studio && !assistantPage ? (
          <StudioAssistant key={me.active_studio.id} identity={[me.user.id, me.active_studio.id].join("/")} />
        ) : null}
      </div>
    </InstantNav.Provider>
  );
}
