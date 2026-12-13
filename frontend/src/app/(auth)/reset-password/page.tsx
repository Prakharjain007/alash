"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { KeyRound, LinkIcon } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Field } from "@/components/shared/form-layout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { AuthIcon, BackToSignIn, PasswordInput } from "@/features/auth/auth-fields";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

const schema = z
  .object({
    password: z.string().min(10, "Use at least 10 characters").max(128),
    confirm: z.string(),
  })
  .refine((v) => v.password === v.confirm, { message: "Passwords don't match", path: ["confirm"] });

function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });
  const errors = form.formState.errors;

  const onSubmit = form.handleSubmit(async ({ password }) => {
    setError(null);
    try {
      await call(api.POST("/api/v1/auth/password-reset/confirm", { body: { token, password } }));
      toast.success("Password updated. Sign in with your new password.");
      router.replace("/login");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't update your password.");
    }
  });

  if (!token) {
    return (
      <div className="space-y-6">
        <AuthIcon icon={LinkIcon} tone="danger" />
        <div className="space-y-1">
          <h1 className="text-ink text-title font-semibold">This link is incomplete</h1>
          <p className="text-ink-soft text-sm">Open the link from your email again, or ask for a new one.</p>
        </div>
        <Link href="/forgot-password" className={cn(buttonVariants({ size: "lg" }), "w-full")}>
          Request a new link
        </Link>
        <BackToSignIn />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <AuthIcon icon={KeyRound} />
      <div className="space-y-1">
        <h1 className="text-ink text-title font-semibold">Choose a new password</h1>
        <p className="text-ink-soft text-sm">Use at least 10 characters.</p>
      </div>
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>
              {error}{" "}
              <Link href="/forgot-password" className="underline">
                Request a new link
              </Link>
              .
            </AlertDescription>
          </Alert>
        ) : null}
        <Field label="New password" required htmlFor="password" error={errors.password?.message}>
          <PasswordInput
            id="password"
            autoComplete="new-password"
            aria-invalid={Boolean(errors.password)}
            aria-describedby={errors.password ? "password-error" : undefined}
            {...form.register("password")}
          />
        </Field>
        <Field label="Repeat password" required htmlFor="confirm" error={errors.confirm?.message}>
          <PasswordInput
            id="confirm"
            autoComplete="new-password"
            aria-invalid={Boolean(errors.confirm)}
            aria-describedby={errors.confirm ? "confirm-error" : undefined}
            {...form.register("confirm")}
          />
        </Field>
        <Button
          type="submit"
          size="lg"
          className="w-full"
          state={form.formState.isSubmitting ? "pending" : "idle"}
          disabled={form.formState.isSubmitting}
        >
          {form.formState.isSubmitting ? "Saving…" : "Save new password"}
        </Button>
      </form>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense>
      <ResetForm />
    </Suspense>
  );
}
