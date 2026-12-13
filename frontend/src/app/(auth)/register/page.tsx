"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Building2, Mail, MailCheck, UserRound } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import { Field } from "@/components/shared/form-layout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { GoogleButton, IconInput, OrDivider, PasswordInput } from "@/features/auth/auth-fields";
import { sameSitePath } from "@/features/auth/use-after-sign-in";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { PRODUCT_NAME } from "@/lib/brand";
import { COUNTRY_NAMES, guessCountry, REGIONS, type Country } from "@/lib/region";

const schema = z.object({
  full_name: z.string().trim().min(1, "Enter your name").max(120),
  studio_name: z.string().trim().max(120),
  country: z.enum(["IN", "US"]),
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
    defaultValues: { full_name: "", studio_name: "", country: "IN", email: "", password: "" },
  });
  const errors = form.formState.errors;
  // First guess from the browser's time zone, set after mount so server and browser render alike.
  useEffect(() => form.setValue("country", guessCountry()), [form]);
  const country = useWatch({ control: form.control, name: "country" });
  const region = REGIONS[country];

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      const { studio_name, country: studioCountry, ...account } = values;
      if (!invited && studio_name.length < 2)
        return form.setError("studio_name", { message: "Enter your studio's name" });
      // The account is made when the emailed link is opened (the same answer is given for an
      // email that already has an account, so sign-up never reveals who is registered).
      await call(
        api.POST("/api/v1/auth/register", {
          body: {
            ...account,
            studio_name: invited ? null : studio_name,
            country: invited ? null : studioCountry,
            next: sameSitePath(next),
          },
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
        <span className="bg-champagne-subtle flex size-12 items-center justify-center rounded-full">
          <MailCheck className="text-burgundy size-6" aria-hidden />
        </span>
        <div className="space-y-1">
          <h1 className="text-ink text-title font-semibold">Check your email</h1>
          <p className="text-ink-soft text-sm">
            We sent a link to <span className="text-ink font-medium break-all">{sentTo}</span>. Open it within
            24 hours to finish creating your account.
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
          .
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
      <GoogleButton label="Sign up with Google" />
      <OrDivider />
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
              className="h-11 pl-9 sm:h-10"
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
                className="h-11 pl-9 sm:h-10"
                aria-invalid={Boolean(errors.studio_name)}
                aria-describedby={errors.studio_name ? "studio_name-error" : "studio_name-hint"}
                {...form.register("studio_name")}
              />
            </IconInput>
          </Field>
        )}
        {invited ? null : (
          <Field
            label="Country"
            required
            htmlFor="country"
            hint={`Prices in ${region.currency} (${region.symbol}), phone numbers ${region.dialCode}, ${
              region.gst ? "GST invoices" : "sales tax"
            }. You can change it until you record your first booking.`}
          >
            <NativeSelect
              id="country"
              className="h-11 sm:h-10"
              aria-describedby="country-hint"
              {...form.register("country")}
            >
              {(Object.keys(COUNTRY_NAMES) as Country[]).map((c) => (
                <option key={c} value={c}>
                  {COUNTRY_NAMES[c]}
                </option>
              ))}
            </NativeSelect>
          </Field>
        )}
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
        <Field
          label="Password"
          required
          htmlFor="password"
          hint="At least 10 characters."
          error={errors.password?.message}
        >
          <PasswordInput
            id="password"
            autoComplete="new-password"
            aria-invalid={Boolean(errors.password)}
            aria-describedby={errors.password ? "password-error" : "password-hint"}
            {...form.register("password")}
          />
        </Field>
        <Button
          type="submit"
          size="lg"
          className="w-full"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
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
