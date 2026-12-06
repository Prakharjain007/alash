"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useState, type ReactNode } from "react";

import { PageContainer, PageHeader } from "@/components/layout/page";
import { SubNav, type SubNavItem } from "@/components/layout/sub-nav";
import { Button, buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import { BillingGate, LockBillingButton } from "@/features/billing/billing-gate";
import { ExpenseDialog, PaymentDialog } from "@/features/billing/dialogs";
import { LetterheadBanner } from "@/features/billing/letterhead-banner";
import { BillingRangeFilter } from "@/features/billing/date-range";

const TABS: SubNavItem[] = [
  { href: "/billing", label: "Overview", match: "exact" },
  { href: "/billing/invoices", label: "Invoices", match: "exact" },
  { href: "/billing/payments", label: "Payments", match: "exact" },
  { href: "/billing/expenses", label: "Expenses", match: "exact" },
  { href: "/billing/suppliers", label: "Suppliers", match: "exact" },
  { href: "/billing/quotations", label: "Quotations", match: "exact" },
  { href: "/billing/reports", label: "Reports", match: "exact" },
];

/** One line under the "Billing" title saying what the current tab shows. */
function describe(pathname: string): string {
  switch (pathname) {
    case "/billing/invoices":
      return "Invoices with their numbers, totals and what has been received.";
    case "/billing/payments":
      return "Every payment gets a receipt number. Mistakes are voided, not deleted.";
    case "/billing/expenses":
      return "Booking costs, studio running costs and what you pay crew and team.";
    case "/billing/reports":
      return "Month by month, money owed, crew earnings and bookings, with Excel export.";
    case "/billing/quotations":
      return "Quotation PDFs you send clients. A revision replaces what the share link shows.";
    default:
      return "Money in and out for the period you choose, month by month.";
  }
}

/**
 * Billing area. The five tab pages share one header (title, actions) and the tab row; invoice
 * pages (new, detail, revise) have their own header with a back link.
 */
export default function BillingLayout({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const isTab = TABS.some((t) => t.href === pathname);
  return (
    <BillingGate>{isTab ? <BillingTabs pathname={pathname}>{children}</BillingTabs> : children}</BillingGate>
  );
}

function BillingTabs({ pathname, children }: { pathname: string; children: ReactNode }) {
  const can = useCan();
  const manage = can("billing.manage");
  const [dialog, setDialog] = useState<"payment" | "expense" | null>(null);
  return (
    <PageContainer>
      <div className="space-y-4">
        <PageHeader
          title="Billing"
          description={describe(pathname)}
          actions={
            <>
              <LockBillingButton />
              {manage ? (
                <>
                  <Button variant="outline" onClick={() => setDialog("payment")}>
                    Record payment
                  </Button>
                  <Button variant="outline" onClick={() => setDialog("expense")}>
                    Add expense
                  </Button>
                  <Link href="/billing/invoices/new" className={buttonVariants()}>
                    New invoice
                  </Link>
                </>
              ) : null}
            </>
          }
        />
        <Suspense>
          <SubNav items={TABS} label="Billing" />
        </Suspense>
      </div>
      <LetterheadBanner />
      {pathname !== "/billing/quotations" ? (
        <Suspense>
          <BillingRangeFilter />
        </Suspense>
      ) : null}
      {children}
      {manage ? (
        <>
          <PaymentDialog
            open={dialog === "payment"}
            onOpenChange={(o) => setDialog(o ? "payment" : null)}
            context={{}}
          />
          <ExpenseDialog open={dialog === "expense"} onOpenChange={(o) => setDialog(o ? "expense" : null)} />
        </>
      ) : null}
    </PageContainer>
  );
}
