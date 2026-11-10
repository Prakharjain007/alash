"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

function Verify() {
  const token = useSearchParams().get("token") ?? "";
  const [state, setState] = useState<{ ok: boolean; message: string } | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current || !token) return;
    started.current = true;
    call(api.POST("/api/v1/auth/email/verify", { body: { token } }))
      .then(() => setState({ ok: true, message: "Your email is confirmed." }))
      .catch((e: unknown) =>
        setState({ ok: false, message: e instanceof ApiError ? e.message : "Couldn't confirm your email." }),
      );
  }, [token]);

  return (
    <div className="space-y-6">
      <h1 className="text-ink text-title font-semibold">Confirm your email</h1>
      {!token ? (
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
      <Link href="/dashboard" className={cn(buttonVariants({ size: "lg" }), "w-full")}>
        Go to your studio
      </Link>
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
