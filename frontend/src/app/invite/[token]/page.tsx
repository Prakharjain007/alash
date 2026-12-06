"use client";

import { CircleAlert, UserPlus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useState } from "react";
import { useQuery } from "@tanstack/react-query";

import { BrandLockup } from "@/components/layout/brand";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { AuthIcon } from "@/features/auth/auth-fields";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

export default function InvitePage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [accepting, setAccepting] = useState(false);
  const invitation = useQuery({
    queryKey: ["invitation", token],
    queryFn: () => call(api.GET("/api/v1/invitations/{token}", { params: { path: { token } } })),
    retry: false,
  });
  const me = useQuery({
    queryKey: ["me-optional"],
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/auth/me");
      return data ?? null;
    },
  });
  const next = encodeURIComponent(`/invite/${token}`);

  async function accept() {
    setAccepting(true);
    setError(null);
    try {
      await call(api.POST("/api/v1/invitations/{token}/accept", { params: { path: { token } } }));
      router.replace("/dashboard");
      router.refresh();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't accept the invitation.");
      setAccepting(false);
    }
  }

  return (
    <main
      id="main"
      tabIndex={-1}
      className="bg-paper flex min-h-dvh flex-col items-center justify-center gap-6 px-4 py-10 sm:px-6"
    >
      <BrandLockup />
      <div className="bg-surface border-line shadow-card w-full max-w-md space-y-6 rounded-2xl border p-5 sm:p-8">
        {invitation.isPending ? (
          <p className="text-ink-soft text-sm" aria-live="polite">
            Checking your invitation…
          </p>
        ) : null}
        {invitation.isError ? (
          <>
            <AuthIcon icon={CircleAlert} tone="danger" />
            <h1 className="text-ink text-title font-semibold">Invitation not available</h1>
            <Alert variant="destructive">
              <AlertDescription>
                {invitation.error instanceof ApiError
                  ? invitation.error.message
                  : "This invitation can't be opened."}{" "}
                Ask the studio to send a new one.
              </AlertDescription>
            </Alert>
          </>
        ) : null}
        {invitation.data ? (
          <>
            <AuthIcon icon={UserPlus} />
            <div className="space-y-1">
              <h1 className="text-ink text-title font-semibold text-balance">
                Join {invitation.data.studio_name}
              </h1>
              <p className="text-ink-soft text-sm">
                You&apos;ve been invited as{" "}
                <span className="text-ink font-medium capitalize">{invitation.data.role}</span>. The
                invitation was sent to <span className="text-ink">{invitation.data.email}</span>.
              </p>
            </div>
            {error ? (
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            ) : null}
            {me.data ? (
              <Button size="lg" className="w-full" onClick={accept} disabled={accepting}>
                {accepting ? "Joining…" : `Join ${invitation.data.studio_name}`}
              </Button>
            ) : me.isPending ? null : (
              <div className="flex flex-col gap-2">
                <Link
                  href={`/register?next=${next}`}
                  className={cn(buttonVariants({ size: "lg" }), "w-full")}
                >
                  Create an account to join
                </Link>
                <Link
                  href={`/login?next=${next}`}
                  className={cn(buttonVariants({ variant: "outline", size: "lg" }), "w-full")}
                >
                  I already have an account
                </Link>
              </div>
            )}
          </>
        ) : null}
      </div>
    </main>
  );
}
