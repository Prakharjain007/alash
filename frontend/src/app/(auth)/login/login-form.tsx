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
import type { Me } from "@/features/auth/me-context";
import { MobilePinSetup, pinSchema } from "@/features/auth/mobile-pin-setup";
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
const pinLoginSchema = phoneSchema.extend({ pin: pinSchema });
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
      <Button
        type="submit"
        size="lg"
        className="w-full"
        state={form.formState.isSubmitting ? "pending" : "idle"}
        disabled={form.formState.isSubmitting}
      >
        {form.formState.isSubmitting ? "Signing in…" : "Sign in"}
      </Button>
    </form>
  );
}

function PhoneLogin() {
  const done = useAfterSignIn();
  const [phone, setPhone] = useState<string | null>(null);
  const [usePin, setUsePin] = useState(false);
  const [setupFor, setSetupFor] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);
  const phoneForm = useForm<z.infer<typeof phoneSchema>>({ resolver: zodResolver(phoneSchema) });
  const codeForm = useForm<z.infer<typeof codeSchema>>({ resolver: zodResolver(codeSchema) });
  const pinForm = useForm<z.infer<typeof pinLoginSchema>>({ resolver: zodResolver(pinLoginSchema) });

  const signInWithPin = pinForm.handleSubmit(async (body) => {
    setError(null);
    try {
      done(await call(api.POST("/api/v1/auth/mpin/login", { body })));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't sign in with MPIN.");
    }
  });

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
      const me = await call(api.POST("/api/v1/auth/otp/verify", { body: { phone, code } }));
      if (me.user.has_mpin) done(me);
      else setSetupFor(me);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't verify the code.");
    }
  });

  if (setupFor) {
    return (
      <section className="space-y-4" aria-labelledby="setup-mpin-title">
        <div className="space-y-1">
          <h2 id="setup-mpin-title" className="font-semibold">
            Set up an MPIN
          </h2>
          <p className="text-ink-soft text-sm">
            Sign in next time with your mobile number and a 6-digit MPIN.
          </p>
        </div>
        <MobilePinSetup linkedPhone={setupFor.user.phone} onComplete={done} />
        <Button type="button" variant="ghost" onClick={() => done(setupFor)}>
          Skip for now
        </Button>
      </section>
    );
  }

  return (
    <div className="space-y-4">
      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      {usePin ? (
        <form onSubmit={signInWithPin} className="space-y-4" noValidate>
          <Field
            label="Mobile number"
            required
            htmlFor="mpin-mobile"
            error={pinForm.formState.errors.phone?.message}
          >
            <PhoneInput id="mpin-mobile" {...pinForm.register("phone")} />
          </Field>
          <Field label="MPIN" required htmlFor="mpin-login" error={pinForm.formState.errors.pin?.message}>
            <Input
              id="mpin-login"
              type="password"
              inputMode="numeric"
              autoComplete="current-password"
              maxLength={6}
              {...pinForm.register("pin")}
            />
          </Field>
          <Button
            type="submit"
            size="lg"
            className="w-full"
            state={pinForm.formState.isSubmitting ? "pending" : "idle"}
            disabled={pinForm.formState.isSubmitting}
          >
            {pinForm.formState.isSubmitting ? "Signing in…" : "Sign in with MPIN"}
          </Button>
        </form>
      ) : phone === null ? (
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
          <Button
            type="submit"
            size="lg"
            className="w-full"
            state={phoneForm.formState.isSubmitting ? "pending" : "idle"}
            disabled={phoneForm.formState.isSubmitting}
          >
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
          <Button
            type="submit"
            size="lg"
            className="w-full"
            state={codeForm.formState.isSubmitting ? "pending" : "idle"}
            disabled={codeForm.formState.isSubmitting}
          >
            {codeForm.formState.isSubmitting ? "Checking…" : "Sign in"}
          </Button>
        </form>
      )}
      <Button
        type="button"
        variant="ghost"
        disabled={
          pinForm.formState.isSubmitting ||
          codeForm.formState.isSubmitting ||
          phoneForm.formState.isSubmitting
        }
        onClick={() => {
          setError(null);
          pinForm.reset();
          setUsePin(!usePin);
        }}
      >
        {usePin ? "Use an SMS code instead" : "Use my MPIN"}
      </Button>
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
