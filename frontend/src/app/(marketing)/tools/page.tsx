import Link from "next/link";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";

export const metadata = { title: "Wedding tools" };

const tools = [
  {
    href: "/tools/wedding-quotation-maker",
    name: "Make a quotation",
    description: "Show a client what the shoot will include and what it will cost before they book.",
  },
  {
    href: "/tools/invitation-maker",
    name: "Make an invitation",
    description: "Create a guest website with the venue and schedule, or make a video in your studio.",
  },
  {
    href: "/billing/invoices/new",
    name: "Create an invoice",
    description: "Bill a client for agreed work. Sign in to your studio to save the invoice.",
  },
];

export default function WeddingToolsPage() {
  return (
    <PageContainer className="mx-auto px-4 py-24 sm:px-6">
      <PageHeader title="Wedding tools" />
      <ul className="grid gap-4 lg:grid-cols-3">
        {tools.map(({ href, name, description }) => (
          <li key={href}>
            <Panel>
              <Link href={href} className="text-ink text-lg font-semibold underline underline-offset-4">
                {name}
              </Link>
              <p className="text-ink-soft mt-2 text-sm">{description}</p>
            </Panel>
          </li>
        ))}
      </ul>
    </PageContainer>
  );
}
