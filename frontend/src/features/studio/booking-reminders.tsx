"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";

import { Panel } from "@/components/layout/page";
import { SettingSwitch } from "@/components/shared/setting-row";
import { Button } from "@/components/ui/button";
import { keys, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

type ReminderDetail = NonNullable<S["BookingReminderSettings"]["details"]>[number];

const DETAILS = {
  no_date: "Function date",
  no_venue: "Venue",
  no_crew: "Assigned crew or team",
  no_contact: "Day-of contact",
} as const;

export function BookingReminders({ studio }: { studio: S["StudioOut"] }) {
  const qc = useQueryClient();
  const current = studio.booking_reminders;
  const [weekly, setWeekly] = useState(current?.weekly ?? false);
  const [daily, setDaily] = useState(current?.daily_before_event ?? false);
  const [details, setDetails] = useState<ReminderDetail[]>(
    current?.details ?? ["no_date", "no_venue", "no_crew", "no_contact"],
  );
  const [busy, setBusy] = useState(false);

  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      const saved = await call(
        api.PATCH("/api/v1/studios/current", {
          body: { booking_reminders: { weekly, daily_before_event: daily, details } },
        }),
      );
      if (!saved.booking_reminders) throw new Error("Booking reminders are unavailable.");
      qc.setQueryData(keys.studio, saved);
      toast.success("Booking reminder settings saved");
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Couldn't save booking reminders.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Panel>
      <form onSubmit={save} className="space-y-4">
        <div className="divide-line divide-y">
          <SettingSwitch
            label="Weekly reminders"
            help="Get one reminder a week for each open booking with missing details."
            checked={weekly}
            disabled={busy}
            onChange={setWeekly}
          />
          <SettingSwitch
            label="Daily in the week before a function"
            help="Get one reminder per day for missing details on functions 1–7 days away."
            checked={daily}
            disabled={busy}
            onChange={setDaily}
          />
        </div>
        <fieldset disabled={busy} className="border-line border-t pt-4">
          <legend className="text-ink px-1 text-sm font-bold">Details to watch</legend>
          <div className="grid gap-2 sm:grid-cols-2">
            {(Object.keys(DETAILS) as ReminderDetail[]).map((detail) => (
              <label
                key={detail}
                className="bg-paper text-ink flex min-h-11 items-center gap-2 rounded-lg px-3 text-sm"
              >
                <input
                  type="checkbox"
                  className="accent-oxblood size-4"
                  checked={details.includes(detail)}
                  onChange={(event) => {
                    const checked = event.target.checked;
                    setDetails((previous) =>
                      checked ? [...previous, detail] : previous.filter((key) => key !== detail),
                    );
                  }}
                />
                {DETAILS[detail]}
              </label>
            ))}
          </div>
        </fieldset>
        <Button type="submit" disabled={busy || ((weekly || daily) && details.length === 0)}>
          {busy ? "Saving…" : "Save reminders"}
        </Button>
        {(weekly || daily) && details.length === 0 ? (
          <p className="text-warning text-sm">Choose at least one detail to enable reminders.</p>
        ) : null}
      </form>
    </Panel>
  );
}
