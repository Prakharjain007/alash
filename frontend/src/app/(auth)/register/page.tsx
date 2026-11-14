"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Building2, Eye, EyeOff, Lock, Mail, UserRound, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState, type ReactNode } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Field } from "@/components/shared/form-layout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { sameSitePath } from "@/features/auth/use-after-sign-in";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { PRODUCT_NAME } from "@/lib/brand";
import { cn } from "@/lib/utils";

/** A field's input with a quiet leading icon (and an optional trailing control). */
function IconInput({
  icon: Icon,
  children,
  trailing,
}: {
  icon: LucideIcon;
  children: ReactNode;
  trailing?: ReactNode;
}) {
  return (
    <div className="relative">
      <Icon
        className="text-ink-muted pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2"
        aria-hidden
      />
      {children}
      {trailing}
    </div>
  );
}

/** Google's own "G" in its brand colours (required by Google's sign-in branding rules). */
function GoogleG() {
  return (
    <svg viewBox="0 0 48 48" className="size-5" aria-hidden>
      <path
        fill="#FFC107"
        d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5Z"
      />
      <path
        fill="#FF3D00"
        d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7Z"
      />
      <path
        fill="#4CAF50"
        d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44Z"
      />
      <path
        fill="#1976D2"
        d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5Z"
      />
    </svg>
  );
}

const schema = z.object({
  full_name: z.string().trim().min(1, "Enter your name").max(120),
  studio_name: z.string().trim().max(120),
  email: z.email("Enter a valid email address"),
  password: z.string().min(10, "Use at least 10 characters").max(128),
});

function RegisterForm() {
  const next = useSearchParams().get("next");
  // People joining from a team invitation belong to that studio; they don't start one.
  const invited = (next ?? "").startsWith("/invite");
  const [error, setError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    // The studio field is hidden for invited people; it still needs a value to validate.
    defaultValues: { full_name: "", studio_name: "", email: "", password: "" },
  });
  const errors = form.formState.errors;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      const { studio_name, ...account } = values;
      if (!invited && studio_name.length < 2)
        return form.setError("studio_name", { message: "Enter your studio's name" });
      // The account is made when the emailed link is opened (the same answer is given for an
      // email that already has an account, so sign-up never reveals who is registered).
      await call(
        api.POST("/api/v1/auth/register", {
          body: { ...account, studio_name: invited ? null : studio_name, next: sameSitePath(next) },
        }),
      );
      setSentTo(account.email);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't create your account.");
    }
  });

  if (sentTo) {
    return (
      <div className="space-y-6">
        <div className="space-y-1">
          <h1 className="text-ink text-title font-semibold">Check your email</h1>
          <p className="text-ink-soft text-sm">
            We sent a link to <span className="text-ink font-medium">{sentTo}</span>. Open it within 24 hours
            to finish creating your account.
          </p>
        </div>
        <p className="text-ink-muted text-caption">
          Nothing there? Check spam, or{" "}
          <button
            type="button"
            className="text-ink underline underline-offset-4"
            onClick={() => setSentTo(null)}
          >
            try again
          </button>
          . Already have an account?{" "}
          <Link href="/login" className="text-ink underline underline-offset-4">
            Sign in
          </Link>
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-ink text-title font-semibold">Create your account</h1>
        <p className="text-ink-soft text-sm">
          {invited
            ? "Make your account, then join your studio's team."
            : `Set up your studio on ${PRODUCT_NAME}. You can add your team later.`}
        </p>
      </div>
      <a
        href="/api/v1/auth/google/start"
        className={cn(buttonVariants({ variant: "outline", size: "lg" }), "w-full gap-2.5")}
      >
        <GoogleG />
        Sign up with Google
      </a>
      <div className="text-ink-muted text-caption flex items-center gap-3" aria-hidden>
        <span className="bg-line h-px flex-1" />
        or
        <span className="bg-line h-px flex-1" />
      </div>
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <Field label="Your name" required htmlFor="full_name" error={errors.full_name?.message}>
          <IconInput icon={UserRound}>
            <Input
              id="full_name"
              autoComplete="name"
              className="h-10 pl-9"
              aria-invalid={Boolean(errors.full_name)}
              aria-describedby={errors.full_name ? "full_name-error" : undefined}
              {...form.register("full_name")}
            />
          </IconInput>
        </Field>
        {invited ? null : (
          <Field
            label="Studio name"
            required
            htmlFor="studio_name"
            hint="Clients see it on galleries, quotations and invoices."
            error={errors.studio_name?.message}
          >
            <IconInput icon={Building2}>
              <Input
                id="studio_name"
                autoComplete="organization"
                placeholder="e.g. Lens & Light Studio"
                className="h-10 pl-9"
                aria-invalid={Boolean(errors.studio_name)}
                aria-describedby={errors.studio_name ? "studio_name-error" : "studio_name-hint"}
                {...form.register("studio_name")}
              />
            </IconInput>
          </Field>
        )}
        <Field label="Email" required htmlFor="email" error={errors.email?.message}>
          <IconInput icon={Mail}>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              className="h-10 pl-9"
              aria-invalid={Boolean(errors.email)}
              aria-describedby={errors.email ? "email-error" : undefined}
              {...form.register("email")}
            />
          </IconInput>
        </Field>
        <Field
          label="Password"
          required
          htmlFor="password"
          hint="At least 10 characters."
          error={errors.password?.message}
        >
          <IconInput
            icon={Lock}
            trailing={
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                aria-pressed={showPassword}
                aria-controls="password"
                aria-label={showPassword ? "Hide" : "Show"}
                className="text-ink-muted hover:text-ink focus-visible:ring-burgundy absolute top-1/2 right-1 flex size-8 -translate-y-1/2 items-center justify-center rounded-md outline-none focus-visible:ring-2"
              >
                {showPassword ? (
                  <EyeOff className="size-4" aria-hidden />
                ) : (
                  <Eye className="size-4" aria-hidden />
                )}
              </button>
            }
          >
            <Input
              id="password"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              className="h-10 pr-10 pl-9"
              aria-invalid={Boolean(errors.password)}
              aria-describedby={errors.password ? "password-error" : "password-hint"}
              {...form.register("password")}
            />
          </IconInput>
        </Field>
        <Button type="submit" size="lg" className="w-full" disabled={form.formState.isSubmitting}>
          {form.formState.isSubmitting ? "Creating account…" : "Create account"}
        </Button>
      </form>
      <p className="text-ink-muted text-caption text-center">
        We&rsquo;ll email you a link to confirm your address. By creating an account you agree to the{" "}
        <Link href="/terms" className="text-ink underline underline-offset-4">
          Terms
        </Link>{" "}
        and{" "}
        <Link href="/privacy" className="text-ink underline underline-offset-4">
          Privacy policy
        </Link>
        .
      </p>
    </div>
  );
}

export default function RegisterPage() {
  return (
    <Suspense>
      <RegisterForm />
    </Suspense>
  );
}
