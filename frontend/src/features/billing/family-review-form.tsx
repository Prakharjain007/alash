"use client";

import { useMutation } from "@tanstack/react-query";
import { Star } from "lucide-react";
import { useState } from "react";

import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

type Info = S["ShareInfo"];
type Tracking = S["WeddingTracking"];

/**
 * After delivery: the family rates the studio and writes a few words. The studio approves it
 * before it shows on its page. The Google review link stays optional, never a gate.
 */
export function FamilyReviewCard({
  token,
  studioName,
  tracking,
  onUpdate,
  className,
}: {
  token: string;
  studioName: string;
  tracking: Tracking;
  onUpdate: (info: Info) => void;
  className?: string;
}) {
  const mine = tracking.my_review;
  const [name, setName] = useState(mine?.name ?? "");
  const [rating, setRating] = useState(mine?.rating ?? 0);
  const [text, setText] = useState(mine?.text ?? "");
  const [editing, setEditing] = useState(!mine);
  const send = useMutation({
    mutationFn: () =>
      call(
        api.POST("/api/v1/share/{token}/review", {
          params: { path: { token } },
          body: { name: name.trim(), rating, text: text.trim() },
        }),
      ),
    onSuccess: (info) => {
      setEditing(false);
      onUpdate(info);
    },
  });
  const google = tracking.review_url ? (
    <a
      href={tracking.review_url}
      target="_blank"
      rel="noopener noreferrer"
      className={buttonVariants({ variant: "outline", className: "h-11 w-full" })}
    >
      <Star className="size-4" aria-hidden /> Also review on Google
    </a>
  ) : null;

  if (mine && !editing)
    return (
      <section aria-labelledby="review-title" className={className}>
        <h2 id="review-title" className="text-section font-semibold">
          Thank you for your review
        </h2>
        <p className="text-ink-soft text-sm">
          {mine.status === "pending"
            ? `${studioName} will see it soon.`
            : `${studioName} has seen it. Thank you!`}
        </p>
        {mine.status === "pending" ? (
          <Button type="button" variant="ghost" className="h-11" onClick={() => setEditing(true)}>
            Change my review
          </Button>
        ) : null}
        {google}
      </section>
    );

  const ready = name.trim().length >= 2 && rating > 0 && text.trim().length >= 3;
  return (
    <section aria-labelledby="review-title" className={className}>
      <h2 id="review-title" className="text-section font-semibold">
        Enjoyed working with {studioName}?
      </h2>
      <p className="text-ink-soft text-sm">
        A few words help other families find them. Entirely optional; the studio chooses what to show.
      </p>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (ready) send.mutate();
        }}
      >
        <fieldset className="space-y-1.5">
          <legend className="text-sm font-medium">Your rating</legend>
          <div className="flex gap-1" role="radiogroup" aria-label="Rating out of 5">
            {[1, 2, 3, 4, 5].map((n) => (
              <button
                key={n}
                type="button"
                role="radio"
                aria-checked={rating === n}
                aria-label={`${n} star${n > 1 ? "s" : ""}`}
                onClick={() => setRating(n)}
                className={cn(
                  "focus-visible:ring-burgundy flex size-11 items-center justify-center rounded-lg focus-visible:ring-2 focus-visible:outline-none",
                  n <= rating ? "text-champagne-deep" : "text-ink-muted",
                )}
              >
                <Star className="size-6" fill={n <= rating ? "currentColor" : "none"} aria-hidden />
              </button>
            ))}
          </div>
        </fieldset>
        <div className="space-y-1.5">
          <Label htmlFor="review-name">Your name</Label>
          <Input
            id="review-name"
            className="h-11"
            maxLength={80}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="review-text">Your review</Label>
          <Textarea
            id="review-text"
            rows={4}
            maxLength={600}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
        </div>
        {send.error ? (
          <p role="alert" className="text-danger text-sm">
            {send.error instanceof ApiError ? send.error.message : "Couldn't send your review. Try again."}
          </p>
        ) : null}
        <Button type="submit" className="h-11 w-full" disabled={!ready || send.isPending}>
          {send.isPending ? "Sending…" : "Send review"}
        </Button>
      </form>
      {google}
    </section>
  );
}
