"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Field } from "@/components/shared/form-layout";
import { ErrorState } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { Me } from "@/features/auth/me-context";
import { clearReferral, takeReferral } from "@/features/growth/referral";
import { useDriveStatus } from "@/features/media/api";
import { LogoUpload } from "@/features/studio/logo-upload";
import { keys, useStudio } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { PRODUCT_NAME } from "@/lib/brand";
import { cn } from "@/lib/utils";

const STEPS = ["Name your studio", "Add your logo", "Google Drive"] as const;

const nameSchema = z.object({ name: z.string().trim().min(2, "Use at least 2 characters").max(120) });

export function Onboarding({ me }: { me: Me }) {
  const router = useRouter();
  const [step, setStep] = useState(me.active_studio ? 1 : 0);
  const [error, setError] = useState<string | null>(null);
  const [finishing, setFinishing] = useState(false);
  // Only once a studio exists (step 3); the endpoint needs one.
  const drive = useDriveStatus(step === 2);
  const form = useForm<z.infer<typeof nameSchema>>({ resolver: zodResolver(nameSchema) });

  const createStudio = form.handleSubmit(async ({ name }) => {
    setError(null);
    try {
      await call(api.POST("/api/v1/studios", { body: { name, referral_code: takeReferral() } }));
      clearReferral();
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
      <div className="mx-auto w-full max-w-xl space-y-8">
        <p className="text-ink text-section font-semibold">{PRODUCT_NAME}</p>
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

          {step === 2 ? (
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

/** Three real steps in order, so they are numbered; finished steps show a tick. */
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
