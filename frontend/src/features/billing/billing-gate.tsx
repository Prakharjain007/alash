"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import { useId, useState, type ReactNode } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { ErrorState, FieldError, RowsSkeleton } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useCan } from "@/features/auth/me-context";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

import { billingKeys, useLockStatus } from "./api";

const schema = z.object({ passcode: z.string().regex(/^\d{4,8}$/, "Enter the 4 to 8 digit passcode") });

/**
 * Asks for the billing passcode. `inline` sits inside a page that already has its h1 (a booking's
 * Money tab, a client's account), so billing unlocks where the person is instead of on another page.
 */
export function UnlockForm({ inline = false }: { inline?: boolean }) {
  const Heading = inline ? "h2" : "h1";
  const inputId = useId();
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { passcode: "" },
  });
  const onSubmit = form.handleSubmit(async ({ passcode }) => {
    setError(null);
    try {
      await call(api.POST("/api/v1/billing/lock/unlock", { body: { passcode } }));
      await qc.invalidateQueries({ queryKey: billingKeys.all });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't unlock billing.");
      form.reset({ passcode: "" });
    }
  });
  return (
    <form
      onSubmit={onSubmit}
      noValidate
      className={cn(
        "bg-surface border-line mx-auto max-w-sm space-y-5 rounded-2xl border p-6 text-center",
        inline ? "shadow-card" : "mt-10 sm:mt-16",
      )}
    >
      <span className="bg-surface-sunken text-ink-soft mx-auto flex size-12 items-center justify-center rounded-full">
        <Lock className="size-5" aria-hidden />
      </span>
      <div>
        <Heading className="text-ink text-section font-semibold">Billing is locked</Heading>
        <p className="text-ink-soft mt-1 text-sm">
          Enter the billing passcode. It relocks after 15 idle minutes.
        </p>
      </div>
      <div className="space-y-1.5 text-left">
        <Label htmlFor={inputId}>Passcode</Label>
        <Input
          id={inputId}
          type="password"
          inputMode="numeric"
          autoComplete="off"
          autoFocus={!inline}
          className="text-center tracking-[0.5em]"
          {...form.register("passcode")}
        />
        <FieldError message={form.formState.errors.passcode?.message ?? error ?? undefined} />
      </div>
      <Button
        type="submit"
        className="w-full"
        state={form.formState.isSubmitting ? "pending" : "idle"}
        disabled={form.formState.isSubmitting}
      >
        {form.formState.isSubmitting ? "Checking…" : "Unlock billing"}
      </Button>
    </form>
  );
}

/** Relocks billing straight away (e.g. before handing the laptop to a client). Hidden when no passcode is set. */
export function LockBillingButton() {
  const qc = useQueryClient();
  const lock = useLockStatus();
  const [busy, setBusy] = useState(false);
  if (!lock.data?.passcode_set || !lock.data.unlocked_until) return null;
  async function lockNow() {
    setBusy(true);
    try {
      await call(api.POST("/api/v1/billing/lock/lock"));
      await qc.invalidateQueries({ queryKey: billingKeys.all });
    } finally {
      setBusy(false);
    }
  }
  return (
    <Button variant="ghost" onClick={lockNow} disabled={busy}>
      <Lock className="size-4" aria-hidden />
      {busy ? "Locking…" : "Lock billing now"}
    </Button>
  );
}

/**
 * Wraps billing pages: hides them from roles without finance access and asks for the passcode.
 * `locked` replaces the passcode form when the page already shows one elsewhere (one form per page).
 */
export function BillingGate({
  children,
  inline = false,
  locked,
}: {
  children: ReactNode;
  inline?: boolean;
  locked?: ReactNode;
}) {
  const can = useCan();
  const lock = useLockStatus();
  if (!can("finance.read")) {
    return <ErrorState error={new ApiError(403, "forbidden", "You don't have permission to do this.")} />;
  }
  if (lock.isPending) return <RowsSkeleton rows={4} />;
  if (lock.isError) return <ErrorState error={lock.error} onRetry={() => lock.refetch()} />;
  if (lock.data.passcode_set && !lock.data.unlocked_until) {
    return locked === undefined ? <UnlockForm inline={inline} /> : <>{locked}</>;
  }
  return <>{children}</>;
}
