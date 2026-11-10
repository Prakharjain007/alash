"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Field } from "@/components/shared/form-layout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

const schema = z.object({ email: z.email("Enter a valid email address") });

export default function ForgotPasswordPage() {
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });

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
      <div className="space-y-1">
        <h1 className="text-ink text-title font-semibold">Reset your password</h1>
        <p className="text-ink-soft text-sm">We&apos;ll email you a link that works for 30 minutes.</p>
      </div>
      {sent ? (
        <Alert className="border-success/25 bg-success-subtle text-ink px-3 py-2.5">
          <AlertDescription className="text-ink">{sent}</AlertDescription>
        </Alert>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          <Field label="Email" required htmlFor="email" error={form.formState.errors.email?.message}>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              className="h-10"
              aria-invalid={Boolean(form.formState.errors.email)}
              aria-describedby={form.formState.errors.email ? "email-error" : undefined}
              {...form.register("email")}
            />
          </Field>
          <Button type="submit" size="lg" className="w-full" disabled={form.formState.isSubmitting}>
            {form.formState.isSubmitting ? "Sending…" : "Email me a reset link"}
          </Button>
        </form>
      )}
      <Link
        href="/login"
        className="text-ink-soft hover:text-ink inline-block text-sm underline underline-offset-4"
      >
        Back to sign in
      </Link>
    </div>
  );
}
