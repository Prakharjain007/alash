import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { FEATURE_ORDER, FEATURE_PAGES } from "@/features/marketing/features/content";
import { FeatureDetail } from "@/features/marketing/features/detail";
import type { FeatureSlug } from "@/features/marketing/site";

/** Only the four focus features have pages; everything else is in the table on /features. */
function pageFor(slug: string) {
  return (FEATURE_ORDER as string[]).includes(slug) ? FEATURE_PAGES[slug as FeatureSlug] : null;
}

export const dynamicParams = false;

export function generateStaticParams() {
  return FEATURE_ORDER.map((slug) => ({ slug }));
}

export async function generateMetadata({ params }: PageProps<"/features/[slug]">): Promise<Metadata> {
  const page = pageFor((await params).slug);
  if (!page) return {};
  return { title: page.metaTitle, description: page.metaDescription, robots: { index: true, follow: true } };
}

export default async function FeatureSlugPage({ params }: PageProps<"/features/[slug]">) {
  const page = pageFor((await params).slug);
  if (!page) notFound();
  return <FeatureDetail page={page} />;
}
