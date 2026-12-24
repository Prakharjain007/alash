import type { Capability } from "@/features/auth/me-context";

const DESTINATIONS = [
  {
    title: "Settings",
    subtitle: "Browse studio settings",
    href: "/settings",
    aliases: "settings preferences configuration",
  },
  {
    title: "Dashboard",
    subtitle: "View your studio overview",
    href: "/dashboard",
    aliases: "home overview studio dashboard",
  },
  {
    title: "Today",
    subtitle: "View today's schedule and priorities",
    href: "/today",
    aliases: "today daily agenda coming up needs attention",
  },
  {
    title: "Leads",
    subtitle: "Review enquiries and follow-ups",
    href: "/leads",
    aliases: "lead enquiries inquiries prospects",
    needs: "clients.read",
  },
  {
    title: "Deliverables",
    subtitle: "Track albums, edits, dispatches, and deadlines",
    href: "/deliverables",
    aliases: "delivery deliveries editing dispatch workflow",
  },
  {
    title: "Crew",
    subtitle: "Browse photographers and other crew",
    href: "/crew",
    aliases: "freelancer crew member videographer photographers",
    needs: "crew.read",
  },
  {
    title: "Team",
    subtitle: "View studio members and invitations",
    href: "/team",
    aliases: "staff teammates members invitations",
  },
  {
    title: "Billing",
    subtitle: "View billing totals",
    href: "/billing",
    aliases: "finance money receivables cash flow outstanding",
    needs: "finance.read",
  },
  {
    title: "Invoices",
    subtitle: "Browse and manage invoices",
    href: "/billing/invoices",
    aliases: "invoice bills gst",
    needs: "finance.read",
  },
  {
    title: "Payments",
    subtitle: "View recorded payments and receipts",
    href: "/billing/payments",
    aliases: "receipt receipts payment collections",
    needs: "finance.read",
  },
  {
    title: "Expenses",
    subtitle: "Review studio spending",
    href: "/billing/expenses",
    aliases: "expense spend costs spending",
    needs: "finance.read",
  },
  {
    title: "Quotations",
    subtitle: "View proposals and quotations",
    href: "/billing/quotations",
    aliases: "quotation estimate quote proposal",
    needs: "finance.read",
  },
  {
    title: "Booking capacity",
    subtitle: "Functions per day and closed dates",
    href: "/settings/availability",
    aliases: "availability closed dates capacity time slots blackout",
    needs: "bookings.write",
  },
  {
    title: "Plan and Spotlight credits",
    subtitle: "Manage your subscription and credits",
    href: "/settings/plan",
    aliases: "subscription pricing plan credits ai credits spotlight events",
    needs: "studio.manage",
  },
  {
    title: "Clients",
    subtitle: "Browse client profiles and their bookings",
    href: "/clients",
    aliases: "client customers people families contacts",
    needs: "clients.read",
  },
  {
    title: "Bookings",
    subtitle: "Browse all weddings and other bookings",
    href: "/bookings",
    aliases: "booking orders weddings events",
  },
  {
    title: "Calendar",
    subtitle: "View the studio schedule",
    href: "/calendar",
    aliases: "calendar schedule dates agenda",
  },
  {
    title: "Tasks",
    subtitle: "Review tasks and follow-ups",
    href: "/tasks",
    aliases: "tasks todos follow ups",
    needs: "clients.read",
  },
  {
    title: "Booking reminders",
    subtitle: "Choose which missing booking details trigger reminders",
    href: "/settings/studio#booking-reminders",
    aliases: "weekly reminder notifications missing details before event",
    needs: "studio.manage",
  },

  {
    title: "Google Drive",
    subtitle: "Connect and manage your storage accounts",
    href: "/settings/drive#connection",
    aliases: "google drive cloud backup connect account sync",
  },
  {
    title: "Photo storage",
    subtitle: "See where your originals are stored",
    href: "/settings/drive#how",
    aliases: "storage space capacity quota originals upload hosting",
  },
  {
    title: "Terms library",
    subtitle: "Edit the terms and conditions on your quotations",
    href: "/settings/billing#terms-library",
    aliases: "terms conditions contract quotation policy",
    needs: "studio.manage",
  },
  {
    title: "Terms of service",
    subtitle: "Read Studio Slate’s terms of service",
    href: "/terms",
    aliases: "legal platform agreement service terms",
  },
  {
    title: "Studio website",
    subtitle: "Edit your public one-page site and enquiry form",
    href: "/settings/page",
    aliases: "studio page public website portfolio landing page enquiry embed slug branding",
  },
  {
    title: "Studio details",
    subtitle: "Edit your studio name, logo and contacts",
    href: "/settings/studio",
    aliases: "studio profile business logo address contacts timezone branding",
    needs: "studio.manage",
  },
  {
    title: "New gallery setup",
    subtitle: "What every new gallery starts with",
    href: "/settings/gallery",
    aliases: "gallery defaults theme watermarks photo",
    needs: "studio.manage",
  },
  {
    title: "Spotlight page",
    subtitle: "Design the Spotlight page guests see",
    href: "/settings/guest-page",
    aliases:
      "spotlight find me guest page selfie face search theme template cover logo fonts colours branding",
    needs: "media.manage",
  },
  {
    title: "Packages",
    subtitle: "Manage booking packages",
    href: "/settings/packages",
    aliases: "package bundles wedding pricing offerings",
    needs: "studio.manage",
  },
  {
    title: "Services and rates",
    subtitle: "Your services with cost and price",
    href: "/settings/services",
    aliases: "service prices rates charges price list",
    needs: "studio.manage",
  },
  {
    title: "Letterheads",
    subtitle: "Edit invoice and receipt branding",
    href: "/settings/billing#letterheads",
    aliases: "invoice receipt logo letterhead gst",
    needs: "studio.manage",
  },
  {
    title: "Billing passcode",
    subtitle: "Manage the PIN for billing",
    href: "/settings/billing#passcode",
    aliases: "billing pin lock password security",
    needs: "studio.manage",
  },
  {
    title: "Message wording",
    subtitle: "Wording of WhatsApp messages",
    href: "/settings/messages",
    aliases: "messages whatsapp email sms templates reminders",
  },
  {
    title: "Import from a spreadsheet",
    subtitle: "Bring clients and bookings from Excel or Sheets",
    href: "/settings/import",
    aliases: "import excel sheets csv migrate clients bookings camtom",
    needs: "clients.write",
  },
  {
    title: "Data and privacy",
    subtitle: "Manage studio data and exports",
    href: "/settings/data",
    aliases: "data privacy download export deletion",
  },
] as const satisfies readonly {
  title: string;
  subtitle: string;
  href: string;
  aliases: string;
  needs?: Capability;
}[];

const FILLER = new Set([
  "a",
  "and",
  "can",
  "change",
  "do",
  "edit",
  "find",
  "for",
  "how",
  "i",
  "is",
  "my",
  "of",
  "open",
  "please",
  "the",
  "to",
  "where",
]);

function words(value: string): string[] {
  return value.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [];
}

export function findDestinations(query: string, can: (capability: Capability) => boolean) {
  const tokens = words(query).filter((word) => !FILLER.has(word));
  if (tokens.join("").length < 2) return [];
  return DESTINATIONS.flatMap((hit) => {
    if ("needs" in hit && !can(hit.needs)) return [];
    const title = words(hit.title);
    const context = words(`${hit.aliases} ${hit.subtitle}`);
    const scores: number[] = tokens.map((token) =>
      title.includes(token)
        ? 4
        : title.some((word) => word.startsWith(token))
          ? 3
          : context.includes(token)
            ? 2
            : context.some((word) => word.startsWith(token))
              ? 1
              : 0,
    );
    return scores.every(Boolean)
      ? [{ ...hit, score: scores.reduce<number>((sum, score) => sum + score, 0) }]
      : [];
  })
    .sort((a, b) => b.score - a.score)
    .slice(0, 5);
}
