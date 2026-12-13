"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { Field } from "@/components/shared/form-layout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatDate } from "@/lib/format";

const KEY = ["studio", "whatsapp-sender"];

/** Settings, Messages: send the app's WhatsApp messages from the studio's own Business number. */
export function WhatsAppNumber() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: KEY, queryFn: () => call(api.GET("/api/v1/studios/current/whatsapp")) });
  const [id, setId] = useState("");
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);

  async function connect() {
    setBusy(true);
    try {
      const out = await call(
        api.PUT("/api/v1/studios/current/whatsapp", {
          body: { phone_number_id: id.trim(), access_token: token.trim(), language: "en" },
        }),
      );
      qc.setQueryData(KEY, out);
      setToken("");
      toast.success("Your WhatsApp number is connected");
    } catch (e) {
      toast.error(
        e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : "Couldn't connect.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function disconnect() {
    setBusy(true);
    try {
      qc.setQueryData(KEY, await call(api.DELETE("/api/v1/studios/current/whatsapp")));
      toast.success("Messages go from Studio Slate's number again");
    } catch (e) {
      showError(e, "Couldn't disconnect.");
    } finally {
      setBusy(false);
    }
  }

  if (q.isError || !q.data) return null;
  const s = q.data;
  return (
    <Panel className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-subsection text-ink font-semibold">Send from your WhatsApp number</h2>
          <p className="text-ink-soft text-sm">
            Selection reminders, guest photo links and sign-in codes come from your WhatsApp Business number
            instead of ours. Meta bills you directly for these messages.
          </p>
        </div>
        {s.connected ? (
          <Badge variant="success">Connected</Badge>
        ) : (
          <Badge variant="outline">Not connected</Badge>
        )}
      </div>
      {s.connected ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-ink text-sm">
            {s.display_phone ?? `Phone number ID ${s.phone_number_id}`}
            {s.connected_at ? (
              <span className="text-ink-muted"> · connected {formatDate(s.connected_at)}</span>
            ) : null}
          </p>
          <Button type="button" variant="outline" disabled={busy} onClick={disconnect}>
            Disconnect
          </Button>
        </div>
      ) : (
        <div className="space-y-3">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label="Phone number ID"
              htmlFor="wa-id"
              hint="From Meta Business settings, WhatsApp, API setup"
            >
              <Input id="wa-id" inputMode="numeric" value={id} onChange={(e) => setId(e.target.value)} />
            </Field>
            <Field
              label="Access token"
              htmlFor="wa-token"
              hint="A permanent system-user token. Stored encrypted."
            >
              <Input
                id="wa-token"
                type="password"
                autoComplete="off"
                value={token}
                onChange={(e) => setToken(e.target.value)}
              />
            </Field>
          </div>
          <div className="flex justify-end">
            <Button
              type="button"
              variant="outline"
              disabled={busy || !id.trim() || token.trim().length < 20}
              onClick={connect}
            >
              {busy ? "Checking…" : "Connect number"}
            </Button>
          </div>
        </div>
      )}
      <details className="text-sm">
        <summary className="text-burgundy cursor-pointer">
          Message templates to create in WhatsApp Manager
        </summary>
        <ul className="mt-2 space-y-2">
          {(s.templates ?? []).map((t) => (
            <li key={t.name} className="bg-surface-sunken rounded-lg p-3">
              <p className="text-ink font-mono text-xs">{t.name}</p>
              <p className="text-ink-soft mt-1">{t.body}</p>
            </li>
          ))}
        </ul>
        <p className="text-ink-muted text-caption mt-2">
          Use the same names. Each {"{0}"}, {"{1}"}… is a variable, in that order.
        </p>
      </details>
    </Panel>
  );
}
