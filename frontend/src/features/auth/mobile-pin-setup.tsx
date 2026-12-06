"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Field } from "@/components/shared/form-layout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { Me } from "@/features/auth/me-context";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

export const pinSchema = z.string().regex(/^[0-9]{6}$/, "Enter a 6-digit MPIN");
const setupSchema = z
  .object({
    code: z.string().regex(/^[0-9]{6}$/, "Enter the 6-digit SMS code"),
    pin: pinSchema,
    confirmPin: z.string(),
  })
  .refine((values) => values.pin === values.confirmPin, {
    path: ["confirmPin"],
    message: "The MPINs do not match",
  });

export function MobilePinSetup({
  linkedPhone,
  onComplete,
}: {
  linkedPhone: string | null;
  onComplete: (me: Me) => void;
}) {
  const [number, setNumber] = useState("");
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof setupSchema>>({ resolver: zodResolver(setupSchema) });
  const errors = form.formState.errors;
  const phone = linkedPhone ?? `+91${number}`;

  async function sendCode() {
    if (sending) return;
    setError(null);
    if (!/^\+91[6-9][0-9]{9}$/.test(phone)) {
      setError("Enter a valid 10-digit Indian mobile number.");
      return;
    }
    setSending(true);
    try {
      await call(api.POST("/api/v1/auth/mpin/request", { body: { phone } }));
      form.reset();
      setSentTo(phone);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't send the code.");
    } finally {
      setSending(false);
    }
  }

  const save = form.handleSubmit(async ({ code, pin }) => {
    if (!sentTo) return;
    setError(null);
    try {
      const me = await call(api.PUT("/api/v1/auth/mpin", { body: { phone: sentTo, code, pin } }));
      form.reset();
      setSentTo(null);
      onComplete(me);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save the MPIN.");
    }
  });

  return (
    <div className="max-w-sm space-y-4">
      {error ? (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      {sentTo ? (
        <form onSubmit={save} className="space-y-4" noValidate>
          <p className="text-ink-soft text-sm" role="status">
            Code sent to {sentTo}.
          </p>
          <Field label="SMS code" htmlFor="mpin-sms" error={errors.code?.message}>
            <Input
              id="mpin-sms"
              autoComplete="one-time-code"
              inputMode="numeric"
              maxLength={6}
              {...form.register("code")}
            />
          </Field>
          <Field label="New MPIN" htmlFor="mpin-new" error={errors.pin?.message}>
            <Input
              id="mpin-new"
              type="password"
              autoComplete="new-password"
              inputMode="numeric"
              maxLength={6}
              {...form.register("pin")}
            />
          </Field>
          <Field label="Confirm MPIN" htmlFor="mpin-confirm" error={errors.confirmPin?.message}>
            <Input
              id="mpin-confirm"
              type="password"
              autoComplete="new-password"
              inputMode="numeric"
              maxLength={6}
              {...form.register("confirmPin")}
            />
          </Field>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={sending || form.formState.isSubmitting}>
              {form.formState.isSubmitting ? "Saving…" : "Save MPIN"}
            </Button>
            <Button
              type="button"
              variant="ghost"
              disabled={sending || form.formState.isSubmitting}
              onClick={() => void sendCode()}
            >
              {sending ? "Sending…" : "Resend code"}
            </Button>
          </div>
        </form>
      ) : (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void sendCode();
          }}
          className="space-y-4"
        >
          {linkedPhone ? (
            <p className="text-ink-soft text-sm">Verify {linkedPhone} by SMS before setting your MPIN.</p>
          ) : (
            <Field label="Mobile number" htmlFor="mpin-phone" hint="Indian mobile number (+91).">
              <Input
                id="mpin-phone"
                type="tel"
                inputMode="numeric"
                autoComplete="tel-national"
                value={number}
                onChange={(event) => {
                  const digits = event.target.value.replace(/\D/g, "");
                  setNumber(
                    digits.length === 12 && digits.startsWith("91") ? digits.slice(2) : digits.slice(0, 10),
                  );
                }}
              />
            </Field>
          )}
          <Button type="submit" disabled={sending}>
            {sending ? "Sending…" : "Send verification code"}
          </Button>
        </form>
      )}
    </div>
  );
}
