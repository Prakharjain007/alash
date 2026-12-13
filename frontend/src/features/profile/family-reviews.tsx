"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Star } from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { showError } from "@/lib/notify";

type FamilyReview = S["FamilyReviewOut"];

export function useFamilyReviews() {
  return useQuery({
    queryKey: ["studio-page", "family-reviews"],
    queryFn: () => call(api.GET("/api/v1/profile/reviews")),
  });
}

function useDecideReview() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ orderId, action }: { orderId: string; action: "approve" | "hide" }) =>
      call(
        api.POST("/api/v1/profile/reviews/{order_id}/{action}", {
          params: { path: { order_id: orderId, action } },
        }),
      ),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["studio-page", "family-reviews"] }),
  });
}

const STATUS: Record<FamilyReview["status"], { label: string; variant: "warning" | "success" | "neutral" }> =
  {
    pending: { label: "Waiting for you", variant: "warning" },
    approved: { label: "On your page", variant: "success" },
    hidden: { label: "Hidden", variant: "neutral" },
  };

/** Stars as text plus icons, so the rating never relies on colour alone. */
function Stars({ rating }: { rating: number }) {
  return (
    <span className="text-champagne-deep inline-flex items-center gap-0.5" aria-label={`${rating} out of 5`}>
      {Array.from({ length: 5 }, (_, i) => (
        <Star key={i} className="size-3.5" fill={i < rating ? "currentColor" : "none"} aria-hidden />
      ))}
    </span>
  );
}

/**
 * Reviews families left on their booking link after delivery. Approving puts one on the page
 * straight away (the server saves it), so `onApproved` adds it to the editor's list too.
 */
export function FamilyReviews({
  readOnly,
  onApproved,
}: {
  readOnly: boolean;
  onApproved: (review: { name: string; event: string; text: string; rating: string }) => void;
}) {
  const reviews = useFamilyReviews();
  const decide = useDecideReview();
  const items = reviews.data ?? [];
  if (items.length === 0) return null;
  return (
    <div className="space-y-3" id="reviews">
      <h3 className="text-subsection font-semibold">From your families</h3>
      <ul className="divide-line border-line divide-y rounded-xl border">
        {items.map((r) => (
          <li key={r.order_id} className="space-y-2 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="min-w-0">
                <span className="text-ink font-medium">{r.name}</span>
                <span className="text-ink-soft text-caption block">
                  {r.order_title}, {formatDate(r.updated_at.slice(0, 10))}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <Stars rating={r.rating} />
                <Badge variant={STATUS[r.status].variant}>{STATUS[r.status].label}</Badge>
              </div>
            </div>
            {r.text ? <p className="text-ink text-sm">{r.text}</p> : null}
            {!readOnly && r.status === "pending" ? (
              <div className="flex gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={decide.isPending}
                  onClick={() =>
                    decide.mutate(
                      { orderId: r.order_id, action: "approve" },
                      {
                        onSuccess: (out) => {
                          onApproved({
                            name: out.name,
                            event: out.order_title.slice(0, 80),
                            text: out.text ?? "",
                            rating: String(out.rating),
                          });
                          toast.success(`${out.name}'s review is on your page`);
                        },
                        onError: (e) => showError(e, "Couldn't approve the review."),
                      },
                    )
                  }
                >
                  Show on page
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  disabled={decide.isPending}
                  onClick={() =>
                    decide.mutate(
                      { orderId: r.order_id, action: "hide" },
                      { onError: (e) => showError(e, "Couldn't hide the review.") },
                    )
                  }
                >
                  Hide
                </Button>
              </div>
            ) : null}
          </li>
        ))}
      </ul>
    </div>
  );
}
