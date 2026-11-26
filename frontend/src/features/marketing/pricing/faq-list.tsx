import type { LucideIcon } from "lucide-react";

export type FaqItem = { q: string; a: string; icon?: LucideIcon };
export type FaqGroup = { id: string; title: string; icon: LucideIcon; items: FaqItem[] };

/** schema.org FAQPage data for search engines (a JSON data block, not an executed script). */
export function FaqJsonLd({ groups }: { groups: FaqGroup[] }) {
  const data = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: groups.flatMap((g) =>
      g.items.map((i) => ({
        "@type": "Question",
        name: i.q,
        acceptedAnswer: { "@type": "Answer", text: i.a },
      })),
    ),
  };
  return (
    <script
      type="application/ld+json"
      // JSON.stringify output with "<" escaped cannot close the script element.
      dangerouslySetInnerHTML={{ __html: JSON.stringify(data).replace(/</g, "\\u003c") }}
    />
  );
}
