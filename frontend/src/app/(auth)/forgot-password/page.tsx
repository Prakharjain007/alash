"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { KeyRound, Mail, MailCheck } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Field } from "@/components/shared/form-layout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AuthIcon, BackToSignIn, IconInput } from "@/features/auth/auth-fields";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

const schema = z.object({ email: z.email("Enter a valid email address") });

export default function ForgotPasswordPage() {
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });
  const emailError = form.formState.errors.email;

  const onSubmit = form.handleSubmit(async ({ email }) => {
    setError(null);
    try {
      const result = await call(api.POST("/api/v1/auth/password-reset/request", { body: { email } }));
      setSent(result.message);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't send the link.");
    }
  });

  return (
    <div className="space-y-6">
      <AuthIcon icon={sent ? MailCheck : KeyRound} />
      <div className="space-y-1">
        <h1 className="text-ink text-title font-semibold">
          {sent ? "Check your email" : "Reset your password"}
        </h1>
        <p className="text-ink-soft text-sm" aria-live="polite">
          {sent ?? "Enter your account's email. We'll send a link that works for 30 minutes."}
        </p>
      </div>
      {sent ? (
        <p className="text-ink-muted text-caption">
          Nothing there? Check spam, or{" "}
          <button
            type="button"
            className="text-ink underline underline-offset-4"
            onClick={() => setSent(null)}
          >
            try again
          </button>
          .
        </p>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          <Field label="Email" required htmlFor="email" error={emailError?.message}>
            <IconInput icon={Mail}>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                className="h-11 pl-9 sm:h-10"
                aria-invalid={Boolean(emailError)}
                aria-describedby={emailError ? "email-error" : undefined}
                {...form.register("email")}
              />
            </IconInput>
          </Field>
          <Button
            type="submit"
            size="lg"
            className="w-full"
            state={form.formState.isSubmitting ? "pending" : "idle"}
            disabled={form.formState.isSubmitting}
          >
            {form.formState.isSubmitting ? "Sending…" : "Email me a reset link"}
          </Button>
        </form>
      )}
      <BackToSignIn />
    </div>
  );
}
