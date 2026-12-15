"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Building2,
  Check,
  CreditCard,
  HardDrive,
  ImagePlus,
  Share2,
  type LucideIcon,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { BrandLockup } from "@/components/layout/brand";
import { Field } from "@/components/shared/form-layout";
import { ErrorState } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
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
import { COUNTRY_NAMES, guessCountry, PENDING_STUDIO_KEY, RegionProvider, type Country } from "@/lib/region";

const STEPS: { label: string; icon: LucideIcon }[] = [
  { label: "Name your studio", icon: Building2 },
  { label: "Add your logo", icon: ImagePlus },
  { label: "Social accounts", icon: Share2 },
  { label: "Choose a plan", icon: CreditCard },
  { label: "Google Drive", icon: HardDrive },
];

const nameSchema = z.object({
  name: z.string().trim().min(2, "Use at least 2 characters").max(120),
  country: z.enum(["IN", "US"]),
});

export function Onboarding({ me }: { me: Me }) {
  const router = useRouter();
  const qc = useQueryClient();
  const [step, setStep] = useState(me.active_studio ? 1 : 0);
  const [error, setError] = useState<string | null>(null);
  const [finishing, setFinishing] = useState(false);
  // Only once a studio exists (the last step); the endpoint needs one.
  const drive = useDriveStatus(step === 4);
  const form = useForm<z.infer<typeof nameSchema>>({
    resolver: zodResolver(nameSchema),
    defaultValues: { name: "", country: "IN" },
  });
  // The browser's time zone is the best first guess; set after mount so server and browser agree.
  // If sign-up couldn't create the studio, keep the name the owner already typed there.
  useEffect(() => {
    form.setValue("country", guessCountry());
    try {
      const pending = sessionStorage.getItem(PENDING_STUDIO_KEY);
      if (pending) form.setValue("name", pending);
    } catch {
      // Storage blocked: the owner types the name again.
    }
  }, [form]);
  const [createdCountry, setCreatedCountry] = useState<Country | null>(null);

  // Once the studio exists, stepping back to its name edits it rather than making a second one.
  const hasStudio = Boolean(me.active_studio) || createdCountry !== null;
  const createStudio = form.handleSubmit(async ({ name, country }) => {
    setError(null);
    try {
      if (hasStudio) {
        const studio = await call(api.PATCH("/api/v1/studios/current", { body: { name, country } }));
        qc.setQueryData(keys.studio, studio);
      } else {
        await call(api.POST("/api/v1/studios", { body: { name, country } }));
      }
      setCreatedCountry(country);
      setStep(1);
      router.refresh();
    } catch (e) {
      setError(
        e instanceof ApiError
          ? e.message
          : hasStudio
            ? "Couldn't save the studio."
            : "Couldn't create the studio.",
      );
    }
  });

  function backToName(studio: S["StudioOut"]) {
    setError(null);
    form.reset({ name: studio.name, country: studio.country });
    setStep(0);
  }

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
    <RegionProvider
      country={me.active_studio?.country ?? createdCountry}
      timeZone={me.active_studio?.timezone}
    >
      <main id="main" tabIndex={-1} className="bg-paper min-h-dvh px-4 py-10 sm:px-6 sm:py-16">
        <div className={cn("mx-auto w-full space-y-8", step === 3 ? "max-w-4xl" : "max-w-xl")}>
          <BrandLockup />
          <StepIndicator step={step} />

          <div className="bg-surface border-line shadow-card space-y-6 rounded-2xl border p-5 sm:p-8">
            {error ? (
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            ) : null}

            {step === 0 ? (
              <form onSubmit={createStudio} className="space-y-6" noValidate>
                <StepHeading
                  step={0}
                  title="What's your studio called?"
                  body="Clients see this name on galleries, quotes and invoices."
                />
                <Field
                  label="Studio name"
                  required
                  htmlFor="name"
                  error={form.formState.errors.name?.message}
                >
                  <Input
                    id="name"
                    autoFocus
                    placeholder="e.g. Lens & Light Studio"
                    className="h-11 sm:h-10"
                    aria-invalid={Boolean(form.formState.errors.name)}
                    aria-describedby={form.formState.errors.name ? "name-error" : undefined}
                    {...form.register("name")}
                  />
                </Field>
                <Field
                  label="Country"
                  htmlFor="country"
                  hint="Sets your currency, phone code and tax. You can change it in Settings until you record your first booking."
                >
                  <NativeSelect id="country" className="h-11 sm:h-10" {...form.register("country")}>
                    {(Object.keys(COUNTRY_NAMES) as Country[]).map((c) => (
                      <option key={c} value={c}>
                        {COUNTRY_NAMES[c]}
                      </option>
                    ))}
                  </NativeSelect>
                </Field>
                <StepActions>
                  <Button
                    type="submit"
                    size="lg"
                    state={form.formState.isSubmitting ? "pending" : "idle"}
                    disabled={form.formState.isSubmitting}
                  >
                    {form.formState.isSubmitting ? (hasStudio ? "Saving…" : "Creating…") : "Continue"}
                  </Button>
                </StepActions>
              </form>
            ) : null}

            {step === 1 ? <LogoStep onBack={backToName} onNext={() => setStep(2)} /> : null}

            {step === 2 ? <SocialStep onBack={() => setStep(1)} onNext={() => setStep(3)} /> : null}

            {step === 3 ? <PlanStep me={me} onBack={() => setStep(2)} onNext={() => setStep(4)} /> : null}

            {step === 4 ? (
              <div className="space-y-6">
                <StepHeading
                  step={4}
                  title="Your originals stay in your Drive"
                  body="Full-size photos and RAW files are stored in your own Google Drive, in folders named after each wedding and function. You'll connect Drive before your first upload."
                />
                <StepActions onBack={() => setStep(3)}>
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
                </StepActions>
              </div>
            ) : null}
          </div>
        </div>
      </main>
    </RegionProvider>
  );
}

/**
 * Five real steps in order, so they are numbered; finished steps show a tick. Phones get a compact
 * "Step 2 of 5" line with a progress bar, since five labels don't fit at 375px.
 */
function StepIndicator({ step }: { step: number }) {
  return (
    <>
      <div className="space-y-2 sm:hidden">
        <p className="text-ink-soft text-sm">
          Step {step + 1} of {STEPS.length} ·{" "}
          <span className="text-ink font-medium">{STEPS[step]?.label}</span>
        </p>
        <div className="bg-line h-1 overflow-hidden rounded-full" aria-hidden>
          <div
            className="bg-oxblood h-full rounded-full transition-[width] duration-300 motion-reduce:transition-none"
            style={{ width: `${((step + 1) / STEPS.length) * 100}%` }}
          />
        </div>
      </div>
      <ol className="hidden items-start sm:flex" aria-label="Setup steps">
        {STEPS.map(({ label }, index) => {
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
                  current && "bg-oxblood border-oxblood text-paper",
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
    </>
  );
}

/** The step's title with its icon tile (the tile hides on phones to save width). */
function StepHeading({ step, title, body }: { step: number; title: string; body: string }) {
  const Icon = STEPS[step]!.icon;
  return (
    <div className="flex items-start gap-4">
      <span className="bg-champagne-subtle hidden size-12 shrink-0 items-center justify-center rounded-full sm:flex">
        <Icon className="text-burgundy size-6" aria-hidden />
      </span>
      <div className="space-y-1">
        <h1 className="text-ink text-title font-semibold text-balance">{title}</h1>
        <p className="text-ink-soft text-sm">{body}</p>
      </div>
    </div>
  );
}

/** The step's buttons: Back (ghost) on the left when there is a previous step, the rest on the right. */
function StepActions({ onBack, children }: { onBack?: () => void; children: ReactNode }) {
  return (
    <div className="border-line flex flex-col-reverse gap-2 border-t pt-5 sm:flex-row sm:items-center">
      {onBack ? (
        <Button type="button" variant="ghost" size="lg" onClick={onBack} className="sm:mr-auto">
          <ArrowLeft aria-hidden />
          Back
        </Button>
      ) : null}
      <div className="flex flex-col-reverse gap-2 sm:ml-auto sm:flex-row [&>*]:w-full sm:[&>*]:w-auto">
        {children}
      </div>
    </div>
  );
}

function LogoStep({ onBack, onNext }: { onBack: (studio: S["StudioOut"]) => void; onNext: () => void }) {
  const qc = useQueryClient();
  const studio = useStudio();
  if (studio.isError) return <ErrorState error={studio.error} onRetry={() => studio.refetch()} />;
  if (!studio.data) return <p className="text-ink-soft text-sm">Loading…</p>;
  return (
    <div className="space-y-6">
      <StepHeading
        step={1}
        title="Add your logo"
        body="It appears on your galleries and documents. You can change it later."
      />
      <LogoUpload studio={studio.data} onUploaded={(s) => qc.setQueryData(keys.studio, s)} />
      <StepActions onBack={() => onBack(studio.data)}>
        <Button size="lg" variant={studio.data.logo_url ? "default" : "outline"} onClick={onNext}>
          {studio.data.logo_url ? "Continue" : "Skip for now"}
        </Button>
      </StepActions>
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
function SocialStep({ onBack, onNext }: { onBack: () => void; onNext: () => void }) {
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
        step={2}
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
      <StepActions onBack={onBack}>
        <Button type="button" size="lg" variant="outline" onClick={onNext}>
          Skip for now
        </Button>
        <Button
          type="submit"
          size="lg"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Saving…" : "Continue"}
        </Button>
      </StepActions>
    </form>
  );
}

/** The trial has already started; the owner picks what follows it (or decides later). */
function PlanStep({ me, onBack, onNext }: { me: Me; onBack: () => void; onNext: () => void }) {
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
        step={3}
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
      <StepActions onBack={onBack}>
        <Button size="lg" onClick={onNext}>
          {next ? "Continue" : "Decide later"}
        </Button>
      </StepActions>
      <ChoosePlanDialog
        plan={choosing}
        sub={s}
        prefill={{ name: me.user.full_name, email: me.user.email, contact: me.user.phone }}
        onClose={() => setChoosing(null)}
      />
    </div>
  );
}
