"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";
import { sameSitePath } from "@/features/auth/use-after-sign-in";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

type Result = { ok: boolean; message: string };

/**
 * Two kinds of emailed link land here:
 * - `?signup=` finishes creating an account: it signs in, makes the studio named at sign-up and
 *   continues (to an invitation, or setup);
 * - `?token=` confirms the email of an account that already exists.
 */
function Verify() {
  const params = useSearchParams();
  const signup = params.get("signup") ?? "";
  const token = params.get("token") ?? "";
  const router = useRouter();
  const queryClient = useQueryClient();
  const [state, setState] = useState<Result | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current || (!signup && !token)) return;
    started.current = true;
    const failed = (fallback: string) => (e: unknown) =>
      setState({ ok: false, message: e instanceof ApiError ? e.message : fallback });
    if (signup) {
      call(api.POST("/api/v1/auth/register/confirm", { body: { token: signup } }))
        .then(async ({ me, studio_name, next }) => {
          queryClient.clear(); // anything cached while signed out is now wrong
          if (studio_name && !me.active_studio)
            try {
              await call(api.POST("/api/v1/studios", { body: { name: studio_name } }));
            } catch {
              // Setup asks for the name again if this didn't go through.
            }
          setState({ ok: true, message: "Your account is ready." });
          router.replace(sameSitePath(next) ?? "/onboarding");
          router.refresh();
        })
        .catch(failed("Couldn't finish creating your account."));
      return;
    }
    call(api.POST("/api/v1/auth/email/verify", { body: { token } }))
      .then(() => setState({ ok: true, message: "Your email is confirmed." }))
      .catch(failed("Couldn't confirm your email."));
  }, [signup, token, router, queryClient]);

  return (
    <div className="space-y-6">
      <h1 className="text-ink text-title font-semibold">
        {signup ? "Finishing your account" : "Confirm your email"}
      </h1>
      {!signup && !token ? (
        <Alert variant="destructive">
          <AlertDescription>This link is incomplete. Open the link from your email again.</AlertDescription>
        </Alert>
      ) : state === null ? (
        <p className="text-ink-soft text-sm" aria-live="polite">
          Checking your link…
        </p>
      ) : (
        <Alert
          variant={state.ok ? "default" : "destructive"}
          className={state.ok ? "border-success/25 bg-success-subtle px-3 py-2.5" : undefined}
        >
          <AlertDescription className={state.ok ? "text-ink" : undefined}>{state.message}</AlertDescription>
        </Alert>
      )}
      {signup && state && !state.ok ? (
        <Link href="/register" className={cn(buttonVariants({ size: "lg" }), "w-full")}>
          Sign up again
        </Link>
      ) : signup ? null : (
        <Link href="/dashboard" className={cn(buttonVariants({ size: "lg" }), "w-full")}>
          Go to your studio
        </Link>
      )}
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense>
      <Verify />
    </Suspense>
  );
}
