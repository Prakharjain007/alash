"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { BrandLockup } from "@/components/layout/brand";
import { Field } from "@/components/shared/form-layout";
import { ErrorState } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PhoneInput } from "@/components/shared/phone-input";
import { SocialIcon } from "@/components/shared/social-icon";
import { optionalMobile } from "@/lib/phone";
import type { Me } from "@/features/auth/me-context";
import { useDriveStatus } from "@/features/media/api";
import type { S } from "@/features/studio-data";
import { useSubscription } from "@/features/subscription/api";
import { ChoosePlanDialog, PlanCards } from "@/features/subscription/plan-picker";
import { LogoUpload } from "@/features/studio/logo-upload";
import { keys, useStudio } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

const STEPS = [
  "Name your studio",
  "Add your logo",
  "Social accounts",
  "Choose a plan",
  "Google Drive",
] as const;

const nameSchema = z.object({ name: z.string().trim().min(2, "Use at least 2 characters").max(120) });

export function Onboarding({ me }: { me: Me }) {
  const router = useRouter();
  const [step, setStep] = useState(me.active_studio ? 1 : 0);
  const [error, setError] = useState<string | null>(null);
  const [finishing, setFinishing] = useState(false);
  // Only once a studio exists (the last step); the endpoint needs one.
  const drive = useDriveStatus(step === 4);
  const form = useForm<z.infer<typeof nameSchema>>({ resolver: zodResolver(nameSchema) });

  const createStudio = form.handleSubmit(async ({ name }) => {
    setError(null);
    try {
      await call(api.POST("/api/v1/studios", { body: { name } }));
      setStep(1);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't create the studio.");
    }
  });

  async function finish() {
    setFinishing(true);
    setError(null);
    try {
      await call(api.POST("/api/v1/studios/current/onboarding/complete"));
      router.replace("/dashboard");
      router.refresh();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't finish setup.");
      setFinishing(false);
    }
  }

  return (
    <main id="main" className="bg-paper min-h-dvh px-4 py-10 sm:px-6 sm:py-16">
      <div className={cn("mx-auto w-full space-y-8", step === 3 ? "max-w-4xl" : "max-w-xl")}>
        <BrandLockup />
        <StepIndicator step={step} />

        <div className="bg-surface border-line space-y-6 rounded-lg border p-6 sm:p-8">
          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}

          {step === 0 ? (
            <form onSubmit={createStudio} className="space-y-6" noValidate>
              <StepHeading
                title="What's your studio called?"
                body="Clients see this name on galleries, quotes and invoices."
              />
              <Field label="Studio name" required htmlFor="name" error={form.formState.errors.name?.message}>
                <Input
                  id="name"
                  autoFocus
                  placeholder="e.g. Lens & Light Studio"
                  className="h-10"
                  aria-invalid={Boolean(form.formState.errors.name)}
                  aria-describedby={form.formState.errors.name ? "name-error" : undefined}
                  {...form.register("name")}
                />
              </Field>
              <div className="flex justify-end">
                <Button type="submit" size="lg" disabled={form.formState.isSubmitting}>
                  {form.formState.isSubmitting ? "Creating…" : "Continue"}
                </Button>
              </div>
            </form>
          ) : null}

          {step === 1 ? <LogoStep onNext={() => setStep(2)} /> : null}

          {step === 2 ? <SocialStep onNext={() => setStep(3)} /> : null}

          {step === 3 ? <PlanStep me={me} onNext={() => setStep(4)} /> : null}

          {step === 4 ? (
            <div className="space-y-6">
              <StepHeading
                title="Your originals stay in your Drive"
                body="Full-size photos and RAW files are stored in your own Google Drive, in folders named after each wedding and function. You'll connect Drive before your first upload."
              />
              <div className="flex flex-wrap justify-end gap-2">
                {drive.data?.configured ? (
                  <a
                    href="/api/v1/media/drive/connect"
                    className={cn(buttonVariants({ variant: "outline", size: "lg" }))}
                  >
                    Connect Google Drive now
                  </a>
                ) : null}
                <Button size="lg" onClick={finish} disabled={finishing}>
                  {finishing ? "Opening your studio…" : "Go to my studio"}
                </Button>
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </main>
  );
}

/** Five real steps in order, so they are numbered; finished steps show a tick. */
function StepIndicator({ step }: { step: number }) {
  return (
    <ol className="flex items-start" aria-label="Setup steps">
      {STEPS.map((label, index) => {
        const done = index < step;
        const current = index === step;
        return (
          <li
            key={label}
            className="relative flex flex-1 flex-col items-center gap-2 text-center"
            aria-current={current ? "step" : undefined}
          >
            {index > 0 ? (
              <span
                aria-hidden
                className={cn(
                  "absolute top-4 right-[calc(50%+1.25rem)] h-px w-[calc(100%-2.5rem)]",
                  index <= step ? "bg-oxblood" : "bg-line-strong",
                )}
              />
            ) : null}
            <span
              className={cn(
                "relative flex size-8 items-center justify-center rounded-full border text-sm font-semibold",
                current && "bg-oxblood border-oxblood text-white",
                done && "border-oxblood bg-surface text-ink",
                !current && !done && "border-line-strong bg-surface text-ink-muted",
              )}
            >
              {done ? <Check className="size-4" aria-hidden /> : index + 1}
              <span className="sr-only">{done ? ", done" : current ? ", current step" : ""}</span>
            </span>
            <span className={cn("text-caption px-1", current ? "text-ink font-medium" : "text-ink-soft")}>
              {label}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function StepHeading({ title, body }: { title: string; body: string }) {
  return (
    <div className="space-y-1">
      <h1 className="text-ink text-title font-semibold text-balance">{title}</h1>
      <p className="text-ink-soft text-sm">{body}</p>
    </div>
  );
}

function LogoStep({ onNext }: { onNext: () => void }) {
  const qc = useQueryClient();
  const studio = useStudio();
  if (studio.isError) return <ErrorState error={studio.error} onRetry={() => studio.refetch()} />;
  if (!studio.data) return <p className="text-ink-soft text-sm">Loading…</p>;
  return (
    <div className="space-y-6">
      <StepHeading
        title="Add your logo"
        body="It appears on your galleries and documents. You can change it later."
      />
      <LogoUpload studio={studio.data} onUploaded={(s) => qc.setQueryData(keys.studio, s)} />
      <div className="flex justify-end">
        <Button size="lg" variant={studio.data.logo_url ? "default" : "outline"} onClick={onNext}>
          {studio.data.logo_url ? "Continue" : "Skip for now"}
        </Button>
      </div>
    </div>
  );
}

const link = z.union([z.literal(""), z.url("Enter a full link starting with https://")]);
const socialSchema = z.object({
  whatsapp: optionalMobile,
  instagram: link,
  facebook: link,
  youtube: link,
  website: link,
});
type Social = z.infer<typeof socialSchema>;
const SOCIAL: { name: Exclude<keyof Social, "whatsapp">; label: string; placeholder: string }[] = [
  { name: "instagram", label: "Instagram", placeholder: "e.g. https://instagram.com/yourstudio" },
  { name: "facebook", label: "Facebook", placeholder: "e.g. https://facebook.com/yourstudio" },
  { name: "youtube", label: "YouTube", placeholder: "e.g. https://youtube.com/@yourstudio" },
  { name: "website", label: "Website", placeholder: "e.g. https://yourstudio.in" },
];

/** Optional: the studio's accounts, linked on quotations, invoices, galleries and guest pages. */
function SocialStep({ onNext }: { onNext: () => void }) {
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<Social>({
    resolver: zodResolver(socialSchema),
    defaultValues: { whatsapp: "", instagram: "", facebook: "", youtube: "", website: "" },
  });
  const errors = form.formState.errors;
  const save = form.handleSubmit(async (v) => {
    setError(null);
    const body = Object.fromEntries(Object.entries(v).filter(([, x]) => x.trim())) as Partial<Social>;
    if (Object.keys(body).length === 0) return onNext();
    try {
      const studio = await call(api.PATCH("/api/v1/studios/current", { body }));
      qc.setQueryData(keys.studio, studio);
      onNext();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save the links.");
    }
  });
  return (
    <form onSubmit={save} className="space-y-6" noValidate>
      <StepHeading
        title="Where can clients follow you?"
        body="Optional. Your accounts become clickable links on quotations, invoices, galleries and guest photo pages. You can change them later in Settings."
      />
      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      <div className="grid gap-4">
        <Field
          label={
            <span className="inline-flex items-center gap-1.5">
              <SocialIcon kind="whatsapp" className="text-ink-soft size-4" />
              WhatsApp number
            </span>
          }
          htmlFor="social-whatsapp"
          error={errors.whatsapp?.message}
        >
          <PhoneInput
            id="social-whatsapp"
            aria-invalid={Boolean(errors.whatsapp)}
            {...form.register("whatsapp")}
          />
        </Field>
        {SOCIAL.map((f) => (
          <Field
            key={f.name}
            label={
              <span className="inline-flex items-center gap-1.5">
                <SocialIcon kind={f.name} className="text-ink-soft size-4" />
                {f.label}
              </span>
            }
            htmlFor={`social-${f.name}`}
            error={errors[f.name]?.message}
          >
            <Input
              id={`social-${f.name}`}
              type="url"
              inputMode="url"
              placeholder={f.placeholder}
              aria-invalid={Boolean(errors[f.name])}
              {...form.register(f.name)}
            />
          </Field>
        ))}
      </div>
      <div className="flex justify-end gap-2">
        <Button type="button" size="lg" variant="ghost" onClick={onNext}>
          Skip for now
        </Button>
        <Button type="submit" size="lg" disabled={form.formState.isSubmitting}>
          {form.formState.isSubmitting ? "Saving…" : "Continue"}
        </Button>
      </div>
    </form>
  );
}

/** The trial has already started; the owner picks what follows it (or decides later). */
function PlanStep({ me, onNext }: { me: Me; onNext: () => void }) {
  const sub = useSubscription();
  const [choosing, setChoosing] = useState<S["PlanOut"] | null>(null);
  if (sub.isError) return <ErrorState error={sub.error} onRetry={() => sub.refetch()} />;
  if (!sub.data) return <p className="text-ink-soft text-sm">Loading…</p>;
  const s = sub.data;
  const trialEnd = s.trial_ends_at ? formatDate(s.trial_ends_at) : null;
  const next = s.renews_with ?? s.scheduled_plan;
  return (
    <div className="space-y-6">
      <StepHeading
        title="Choose your plan"
        body={
          s.status === "trialing" && trialEnd
            ? `Your ${s.trial_days}-day free trial has started with everything included. Pick the plan to continue with after ${trialEnd}. Nothing is charged before then, and you can change it any time in Settings.`
            : "Pick the plan for your studio. You can change it any time in Settings."
        }
      />
      {next ? (
        <Alert className="border-success/20 bg-success-subtle px-4 py-3">
          <AlertDescription className="text-ink">
            {next.name} is set to start {trialEnd ? `when your trial ends on ${trialEnd}` : "next"}.
          </AlertDescription>
        </Alert>
      ) : null}
      {!s.payments_configured ? (
        <Alert className="border-info/20 bg-info-subtle px-4 py-3">
          <AlertDescription className="text-ink-soft">
            Online payments aren&apos;t set up yet, so paid plans can be chosen later from Settings.
          </AlertDescription>
        </Alert>
      ) : null}
      <PlanCards sub={s} onChoose={setChoosing} className="md:grid-cols-3" />
      <div className="flex flex-wrap justify-end gap-2">
        <Button size="lg" onClick={onNext}>
          {next ? "Continue" : "Decide later"}
        </Button>
      </div>
      <ChoosePlanDialog
        plan={choosing}
        sub={s}
        prefill={{ name: me.user.full_name, email: me.user.email, contact: me.user.phone }}
        onClose={() => setChoosing(null)}
      />
    </div>
  );
}
