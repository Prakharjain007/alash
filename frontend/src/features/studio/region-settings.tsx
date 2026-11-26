"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { Field, FormActions } from "@/components/shared/form-layout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/native-select";
import { keys, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { COUNTRY_NAMES, REGIONS, TIME_ZONES, type Country } from "@/lib/region";

/**
 * Country and time zone. The country sets the currency, phone code and tax (GST in India, one plain
 * rate in the US), so the API only lets it change before the studio has recorded any money.
 * The page gives it a key from the saved values, so it starts over after a save.
 */
export function RegionSettings({ studio }: { studio: S["StudioOut"] }) {
  const qc = useQueryClient();
  const router = useRouter();
  const [country, setCountry] = useState<Country>(studio.country);
  const [timeZone, setTimeZone] = useState(studio.timezone);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const zones = TIME_ZONES[country];
  const changed = country !== studio.country || timeZone !== studio.timezone;

  function pickCountry(next: Country) {
    setCountry(next);
    if (!TIME_ZONES[next].some((z) => z.value === timeZone)) setTimeZone(REGIONS[next].defaultTimeZone);
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSaving(true);
    try {
      const saved = await call(
        api.PATCH("/api/v1/studios/current", { body: { country, timezone: timeZone } }),
      );
      qc.setQueryData(keys.studio, saved);
      toast.success("Region saved");
      router.refresh(); // the signed-in area re-reads the studio's currency and time zone
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't save the region.");
    } finally {
      setSaving(false);
    }
  }

  const region = REGIONS[country];
  return (
    <Panel>
      <form onSubmit={save} noValidate className="space-y-4">
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field
            label="Country"
            htmlFor="region-country"
            hint={`Prices in ${region.currency} (${region.symbol}), phone numbers ${region.dialCode}, ${
              region.gst ? "GST" : "one sales tax rate"
            }.`}
          >
            <NativeSelect
              id="region-country"
              value={country}
              onChange={(e) => pickCountry(e.target.value as Country)}
            >
              {(Object.keys(COUNTRY_NAMES) as Country[]).map((c) => (
                <option key={c} value={c}>
                  {COUNTRY_NAMES[c]}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Time zone" htmlFor="region-tz" hint="Used for reminders, today's view and reports.">
            <NativeSelect
              id="region-tz"
              value={timeZone}
              onChange={(e) => setTimeZone(e.target.value)}
              disabled={zones.length === 1}
            >
              {zones.map((z) => (
                <option key={z.value} value={z.value}>
                  {z.label}
                </option>
              ))}
            </NativeSelect>
          </Field>
        </div>
        <p className="text-caption text-ink-muted">
          The country can be changed only until the studio records its first booking, payment, invoice,
          expense or priced package.
        </p>
        <FormActions>
          <Button type="submit" variant="outline" disabled={!changed || saving}>
            {saving ? "Saving…" : "Save region"}
          </Button>
        </FormActions>
      </form>
    </Panel>
  );
}
