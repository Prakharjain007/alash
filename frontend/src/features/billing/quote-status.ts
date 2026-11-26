import type { S } from "@/features/studio-data";
import { formatDate } from "@/lib/format";

export type QuoteBadge = { label: string; variant: "success" | "info" | "neutral" | "warning" };

const KIND_LABEL: Record<S["QuoteKind"], string> = {
  built: "Made in the app",
  pdf: "PDF",
  jpeg: "Photo (JPG)",
  png: "Image (PNG)",
};

export function kindLabel(kind: S["QuoteKind"]): string {
  return KIND_LABEL[kind];
}

/** Where the quotation stands, from the family's side: draft, sent, accepted online, or agreed. */
export function quoteStatus(q: S["QuotationOut"]): QuoteBadge {
  if (q.accepted_version) return { label: `Agreed, version ${q.accepted_version}`, variant: "success" };
  if (q.client_accepted_version)
    return {
      label: `Accepted by ${q.client_accepted_name ?? "the family"}, version ${q.client_accepted_version}`,
      variant: "success",
    };
  const latest = q.versions[0];
  if (q.editable) return { label: "Draft, not sent", variant: "neutral" };
  if (latest?.sent_at) return { label: `Sent ${formatDate(latest.sent_at)}`, variant: "info" };
  return { label: "Uploaded, not sent", variant: "neutral" };
}
