"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { Mail, Smartphone } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Field } from "@/components/shared/form-layout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { GoogleButton, IconInput, OrDivider, PasswordInput } from "@/features/auth/auth-fields";
import { useAfterSignIn } from "@/features/auth/use-after-sign-in";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { PhoneInput } from "@/components/shared/phone-input";
import { mobile } from "@/lib/phone";

const emailSchema = z.object({
  email: z.email("Enter a valid email address"),
  password: z.string().min(1, "Enter your password"),
});

const phoneSchema = z.object({ phone: mobile });
const codeSchema = z.object({ code: z.string().regex(/^\d{6}$/, "Enter the 6-digit code") });

function EmailLogin() {
  const done = useAfterSignIn();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof emailSchema>>({ resolver: zodResolver(emailSchema) });
  const errors = form.formState.errors;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      done(await call(api.POST("/api/v1/auth/login", { body: values })));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't sign in. Try again.");
    }
  });

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      <Field label="Email" required htmlFor="email" error={errors.email?.message}>
        <IconInput icon={Mail}>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            className="h-11 pl-9 sm:h-10"
            aria-invalid={Boolean(errors.email)}
            aria-describedby={errors.email ? "email-error" : undefined}
            {...form.register("email")}
          />
        </IconInput>
      </Field>
      <Field label="Password" required htmlFor="password" error={errors.password?.message}>
        <PasswordInput
          id="password"
          autoComplete="current-password"
          aria-invalid={Boolean(errors.password)}
          aria-describedby={errors.password ? "password-error" : undefined}
          {...form.register("password")}
        />
      </Field>
      <p className="-mt-2 text-right">
        <Link
          href="/forgot-password"
          className="text-ink-soft hover:text-ink text-sm underline-offset-4 hover:underline"
        >
          Forgot password?
        </Link>
      </p>
      <Button type="submit" size="lg" className="w-full" disabled={form.formState.isSubmitting}>
        {form.formState.isSubmitting ? "Signing in…" : "Sign in"}
      </Button>
    </form>
  );
}

function PhoneLogin() {
  const done = useAfterSignIn();
  const [phone, setPhone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const phoneForm = useForm<z.infer<typeof phoneSchema>>({ resolver: zodResolver(phoneSchema) });
  const codeForm = useForm<z.infer<typeof codeSchema>>({ resolver: zodResolver(codeSchema) });

  const sendCode = phoneForm.handleSubmit(async ({ phone: value }) => {
    setError(null);
    try {
      await call(api.POST("/api/v1/auth/otp/request", { body: { phone: value } }));
      setPhone(value);
    } catch (e) {
      setError(e instanceof ApiError ? (e.fieldErrors().phone ?? e.message) : "Couldn't send the code.");
    }
  });

  const verify = codeForm.handleSubmit(async ({ code }) => {
    if (!phone) return;
    setError(null);
    try {
      done(await call(api.POST("/api/v1/auth/otp/verify", { body: { phone, code } })));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't verify the code.");
    }
  });

  return (
    <div className="space-y-4">
      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      {phone === null ? (
        <form onSubmit={sendCode} className="space-y-4" noValidate>
          <Field
            label="Mobile number"
            required
            htmlFor="phone"
            hint="We'll text you a 6-digit code."
            error={phoneForm.formState.errors.phone?.message}
          >
            <PhoneInput
              id="phone"
              aria-invalid={Boolean(phoneForm.formState.errors.phone)}
              {...phoneForm.register("phone")}
            />
          </Field>
          <Button type="submit" size="lg" className="w-full" disabled={phoneForm.formState.isSubmitting}>
            {phoneForm.formState.isSubmitting ? "Sending…" : "Send code"}
          </Button>
        </form>
      ) : (
        <form onSubmit={verify} className="space-y-4" noValidate>
          <p className="text-ink-soft text-sm">
            We sent a 6-digit code to {phone}.{" "}
            <button
              type="button"
              className="text-ink rounded-sm underline underline-offset-4"
              onClick={() => setPhone(null)}
            >
              Change number
            </button>
          </p>
          <Field label="Code" required htmlFor="code" error={codeForm.formState.errors.code?.message}>
            <Input
              id="code"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              className="h-11 tracking-[0.4em] sm:h-10"
              aria-invalid={Boolean(codeForm.formState.errors.code)}
              {...codeForm.register("code")}
            />
          </Field>
          <Button type="submit" size="lg" className="w-full" disabled={codeForm.formState.isSubmitting}>
            {codeForm.formState.isSubmitting ? "Checking…" : "Sign in"}
          </Button>
        </form>
      )}
    </div>
  );
}

export function LoginForm() {
  const params = useSearchParams();
  // Options the server offers (phone stays off until an SMS provider is approved). Until the
  // answer arrives, show everything rather than flash a layout change for most visitors.
  const { data: methods } = useQuery({
    queryKey: ["auth", "methods"],
    queryFn: () => call(api.GET("/api/v1/auth/methods")),
    staleTime: Infinity,
  });
  const google = methods?.google ?? true;
  const phone = methods?.phone ?? true;
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-ink text-title font-semibold">Welcome back</h1>
        <p className="text-ink-soft text-sm">Sign in to your studio.</p>
      </div>
      {params.get("error") === "google" ? (
        <Alert variant="destructive">
          <AlertDescription>
            Google sign-in didn&apos;t finish. Try again or use another method.
          </AlertDescription>
        </Alert>
      ) : null}
      {google ? (
        <>
          <GoogleButton label="Sign in with Google" />
          <OrDivider />
        </>
      ) : null}
      {phone ? (
        <Tabs defaultValue="email">
          <TabsList className="grid w-full grid-cols-2">
            <TabsTrigger value="email">
              <Mail aria-hidden />
              Email
            </TabsTrigger>
            <TabsTrigger value="phone">
              <Smartphone aria-hidden />
              Phone
            </TabsTrigger>
          </TabsList>
          <TabsContent value="email" className="pt-4">
            <EmailLogin />
          </TabsContent>
          <TabsContent value="phone" className="pt-4">
            <PhoneLogin />
          </TabsContent>
        </Tabs>
      ) : (
        <EmailLogin />
      )}
    </div>
  );
}
