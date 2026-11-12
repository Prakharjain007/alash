"use client";

import { ShieldCheck } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";

import { PageContainer, PageHeader, Panel } from "@/components/layout/page";
import { Field } from "@/components/shared/form-layout";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

/**
 * The admin area's second step: platform admins enter a code from an authenticator app once per
 * session (set it up the first time). The API enforces this on every admin route; this screen
 * only asks for the code.
 */
export function MfaGate({ children }: { children: ReactNode }) {
  const status = useQuery({
    queryKey: ["auth", "mfa"],
    queryFn: () => call(api.GET("/api/v1/auth/mfa")),
  });
  if (status.isPending) return <RowsSkeleton rows={2} />;
  if (status.isError) return <ErrorState error={status.error} onRetry={() => status.refetch()} />;
  if (status.data.passed) return children;
  return (
    <PageContainer width="form">
      <PageHeader
        title="Confirm it's you"
        description={
          status.data.enabled
            ? "Enter the 6-digit code from your authenticator app to open the admin area."
            : "The admin area needs an authenticator app (Google Authenticator, Microsoft Authenticator, 1Password or similar). Set it up once; after that you'll enter a code each time you sign in."
        }
      />
      {status.data.enabled ? <CodeForm mode="verify" /> : <Setup />}
    </PageContainer>
  );
}

function Setup() {
  const start = useMutation({ mutationFn: () => call(api.POST("/api/v1/auth/mfa/setup")) });
  if (!start.data) {
    return (
      <Panel className="space-y-4">
        {start.isError ? (
          <Alert variant="destructive">
            <AlertDescription>
              {start.error instanceof ApiError ? start.error.message : "Couldn't start the setup."}
            </AlertDescription>
          </Alert>
        ) : null}
        <Button onClick={() => start.mutate()} disabled={start.isPending}>
          <ShieldCheck className="size-4" aria-hidden />
          {start.isPending ? "Preparing…" : "Set up authenticator app"}
        </Button>
      </Panel>
    );
  }
  const { secret, otpauth_uri, qr_svg } = start.data;
  return (
    <Panel className="space-y-5">
      <div className="flex flex-wrap items-start gap-5">
        {/* eslint-disable-next-line @next/next/no-img-element -- QR code made by our API */}
        <img
          src={`data:image/svg+xml;utf8,${encodeURIComponent(qr_svg)}`}
          alt="QR code to add this account to your authenticator app"
          className="border-line bg-surface size-44 rounded-lg border"
        />
        <ol className="text-ink-soft min-w-0 flex-1 list-decimal space-y-2 pl-5 text-sm">
          <li>Open your authenticator app and add an account.</li>
          <li>
            Scan the QR code. On this phone?{" "}
            <a className="text-burgundy underline" href={otpauth_uri}>
              Open in the app
            </a>
            .
          </li>
          <li>
            Or type this key:{" "}
            <code className="bg-surface-sunken text-ink rounded px-1.5 py-0.5 break-all">
              {secret.match(/.{1,4}/g)?.join(" ")}
            </code>
          </li>
          <li>Enter the 6-digit code the app shows.</li>
        </ol>
      </div>
      <CodeForm mode="confirm" />
    </Panel>
  );
}

function CodeForm({ mode }: { mode: "confirm" | "verify" }) {
  const queryClient = useQueryClient();
  const [code, setCode] = useState("");
  const submit = useMutation({
    mutationFn: () =>
      call(
        mode === "confirm"
          ? api.POST("/api/v1/auth/mfa/confirm", { body: { code } })
          : api.POST("/api/v1/auth/mfa/verify", { body: { code } }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["auth", "mfa"] }),
  });
  const form = (
    <form
      className="flex flex-wrap items-end gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        submit.mutate();
      }}
    >
      <Field label="Code from the app" htmlFor="mfa-code" className="w-48">
        <Input
          id="mfa-code"
          inputMode="numeric"
          autoComplete="one-time-code"
          placeholder="e.g. 482915"
          maxLength={6}
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
        />
      </Field>
      <Button type="submit" disabled={code.length !== 6 || submit.isPending}>
        {submit.isPending ? "Checking…" : mode === "confirm" ? "Turn on" : "Continue"}
      </Button>
      {submit.isError ? (
        <p role="alert" className="text-danger w-full text-sm">
          {submit.error instanceof ApiError ? submit.error.message : "Couldn't check the code."}
        </p>
      ) : null}
    </form>
  );
  return mode === "verify" ? <Panel>{form}</Panel> : form;
}
