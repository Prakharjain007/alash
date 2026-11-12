"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Field } from "@/components/shared/form-layout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { sameSitePath } from "@/features/auth/use-after-sign-in";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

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
          Already have one?{" "}
          <Link href="/login" className="text-ink underline underline-offset-4">
            Sign in
          </Link>
        </p>
      </div>
      <a
        href="/api/v1/auth/google/start"
        className={cn(buttonVariants({ variant: "outline", size: "lg" }), "w-full")}
      >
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
          <Input
            id="full_name"
            autoComplete="name"
            className="h-10"
            aria-invalid={Boolean(errors.full_name)}
            aria-describedby={errors.full_name ? "full_name-error" : undefined}
            {...form.register("full_name")}
          />
        </Field>
        {invited ? null : (
          <Field
            label="Studio name"
            required
            htmlFor="studio_name"
            hint="Clients see it on galleries, quotations and invoices."
            error={errors.studio_name?.message}
          >
            <Input
              id="studio_name"
              autoComplete="organization"
              placeholder="e.g. Lens & Light Studio"
              className="h-10"
              aria-invalid={Boolean(errors.studio_name)}
              aria-describedby={errors.studio_name ? "studio_name-error" : "studio_name-hint"}
              {...form.register("studio_name")}
            />
          </Field>
        )}
        <Field label="Email" required htmlFor="email" error={errors.email?.message}>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            className="h-10"
            aria-invalid={Boolean(errors.email)}
            aria-describedby={errors.email ? "email-error" : undefined}
            {...form.register("email")}
          />
        </Field>
        <Field
          label="Password"
          required
          htmlFor="password"
          hint="At least 10 characters."
          error={errors.password?.message}
        >
          <Input
            id="password"
            type="password"
            autoComplete="new-password"
            className="h-10"
            aria-invalid={Boolean(errors.password)}
            aria-describedby={errors.password ? "password-error" : "password-hint"}
            {...form.register("password")}
          />
        </Field>
        <Button type="submit" size="lg" className="w-full" disabled={form.formState.isSubmitting}>
          {form.formState.isSubmitting ? "Creating account…" : "Create account"}
        </Button>
      </form>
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
