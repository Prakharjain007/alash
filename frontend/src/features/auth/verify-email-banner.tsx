"use client";

import { useMutation } from "@tanstack/react-query";

import { Button } from "@/components/ui/button";
import { useMe } from "@/features/auth/me-context";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

/** Shown until an email sign-up confirms their address; lets them ask for a fresh link. */
export function VerifyEmailBanner() {
  const me = useMe();
  const resend = useMutation({ mutationFn: () => call(api.POST("/api/v1/auth/email/resend")) });
  if (!me.user.email || me.user.email_verified) return null;

  return (
    <div className="border-warning/25 bg-warning-subtle text-ink mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-lg border px-4 py-3 text-sm">
      <p className="min-w-0">
        Confirm your email address. We sent a link to <strong>{me.user.email}</strong>.
      </p>
      {resend.isSuccess ? (
        <p role="status" className="text-ink-soft">
          {resend.data.message}
        </p>
      ) : (
        <div className="flex items-center gap-3">
          {resend.error ? (
            <p role="alert" className="text-danger">
              {resend.error.message}
            </p>
          ) : null}
          <Button
            size="sm"
            variant="outline"
            state={resend.status}
            disabled={resend.isPending}
            onClick={() => resend.mutate()}
          >
            {resend.isPending ? "Sending…" : "Send a new link"}
          </Button>
        </div>
      )}
    </div>
  );
}
