"use client";

import { Gift, Globe } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { PageHeader, Panel, Section } from "@/components/layout/page";
import { Field, FormActions } from "@/components/shared/form-layout";
import { Stat, StatGroup } from "@/components/shared/stat";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";
import { whatsappLink } from "@/lib/format";

function PortfolioForm({ p }: { p: S["PortfolioOut"] }) {
  const qc = useQueryClient();
  const [slug, setSlug] = useState(p.slug ?? "");
  const [bio, setBio] = useState(p.bio ?? "");
  const [enabled, setEnabled] = useState(p.enabled);
  const save = useMutation({
    mutationFn: (body: S["PortfolioSettings"]) => call(api.PATCH("/api/v1/portfolio", { body })),
    onSuccess: (data) => {
      qc.setQueryData(["portfolio"], data);
      toast.success("Portfolio saved");
    },
    onError: (e) =>
      toast.error(
        e instanceof ApiError
          ? (Object.values(e.fieldErrors())[0] ?? e.message)
          : "Couldn't save the portfolio.",
      ),
  });
  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate({ enabled, bio: bio.trim() || null, slug: slug.trim().toLowerCase() || null });
      }}
    >
      <label className="text-ink flex items-center gap-2 text-sm font-medium">
        <input
          type="checkbox"
          className="accent-ink size-4"
          checked={enabled}
          onChange={(e) => setEnabled(e.target.checked)}
        />
        Publish my portfolio page
      </label>
      <Field label="Page address" required htmlFor="pf-slug" hint="Lowercase letters, numbers and hyphens.">
        <div className="flex items-center gap-1.5">
          <span className="text-ink-soft text-sm" aria-hidden>
            /p/
          </span>
          <Input
            id="pf-slug"
            value={slug}
            maxLength={60}
            placeholder="your-studio"
            aria-describedby="pf-slug-hint"
            onChange={(e) => setSlug(e.target.value)}
          />
        </div>
      </Field>
      <Field label="About the studio" htmlFor="pf-bio">
        <Textarea
          id="pf-bio"
          rows={4}
          maxLength={1000}
          value={bio}
          onChange={(e) => setBio(e.target.value)}
          placeholder="Candid wedding photography across Rajasthan since 2012."
        />
      </Field>
      <p className="text-ink-muted text-caption">
        The page shows your logo, contact details and social links from your studio profile, plus the
        galleries you mark as featured. Visitors can send you an enquiry.
      </p>
      <FormActions>
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save portfolio"}
        </Button>
      </FormActions>
    </form>
  );
}

export default function PortfolioSettingsPage() {
  const portfolio = useQuery({ queryKey: ["portfolio"], queryFn: () => call(api.GET("/api/v1/portfolio")) });
  const referral = useQuery({ queryKey: ["referral"], queryFn: () => call(api.GET("/api/v1/referral")) });
  return (
    <>
      <PageHeader
        title="Portfolio and referrals"
        description="A public page that shows your work and takes enquiries, and a link to refer other studios."
      />
      <Section icon={Globe} id="pf" title="Portfolio page">
        {portfolio.isPending ? <RowsSkeleton rows={3} /> : null}
        {portfolio.isError ? (
          <ErrorState error={portfolio.error} onRetry={() => portfolio.refetch()} />
        ) : null}
        {portfolio.data ? (
          <Panel className="space-y-5">
            {portfolio.data.url && portfolio.data.enabled ? (
              <div className="bg-surface-sunken flex flex-wrap items-center justify-between gap-3 rounded-lg px-4 py-3">
                <div className="min-w-0">
                  <p className="text-ink-soft text-caption">Live at</p>
                  <a
                    className="text-ink text-sm break-all underline underline-offset-4"
                    href={portfolio.data.url}
                    target="_blank"
                    rel="noopener"
                  >
                    {portfolio.data.url}
                  </a>
                </div>
                <a
                  className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
                  href="/api/v1/portfolio/qr.svg"
                  download="portfolio-qr.svg"
                >
                  Download QR code
                </a>
              </div>
            ) : null}
            <PortfolioForm key={portfolio.data.slug ?? "new"} p={portfolio.data} />
          </Panel>
        ) : null}
      </Section>

      <Section
        icon={Gift}
        id="ref"
        title="Refer a studio"
        description="Share your link with other studios. When one of them pays for a plan, you both get extra days on your plan."
      >
        {referral.isPending ? <RowsSkeleton rows={2} /> : null}
        {referral.isError ? <ErrorState error={referral.error} onRetry={() => referral.refetch()} /> : null}
        {referral.data ? (
          <>
            <Panel className="space-y-4">
              <Field label="Your referral link" htmlFor="ref-link">
                <div className="flex gap-2">
                  <Input
                    id="ref-link"
                    readOnly
                    value={referral.data.link}
                    onFocus={(e) => e.target.select()}
                  />
                  <Button
                    variant="outline"
                    onClick={() =>
                      navigator.clipboard
                        .writeText(referral.data.link)
                        .then(() => toast.success("Link copied"))
                    }
                  >
                    Copy
                  </Button>
                </div>
              </Field>
              <a
                className={cn(buttonVariants({ variant: "outline" }))}
                target="_blank"
                rel="noopener"
                href={whatsappLink(
                  "",
                  `I use this to deliver wedding photos to families and guests. Try it: ${referral.data.link}`,
                )}
              >
                Share on WhatsApp
              </a>
            </Panel>
            <StatGroup className="lg:grid-flow-row lg:grid-cols-2">
              <Stat label="Studios joined" value={referral.data.referred} />
              <Stat label="Paying" value={referral.data.paying} />
            </StatGroup>
          </>
        ) : null}
      </Section>
    </>
  );
}
