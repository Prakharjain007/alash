"use client";

import { useState, useSyncExternalStore } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

type Checklist = components["schemas"]["CoupleChecklist"];

export default function PhotoChecklistPage() {
  const [data, setData] = useState<Checklist>();
  const [selected, setSelected] = useState<string[]>([]);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  // The couple's token travels in the link's #hash, so it never reaches server logs.
  const token = useSyncExternalStore(
    (changed) => {
      window.addEventListener("hashchange", changed);
      return () => window.removeEventListener("hashchange", changed);
    },
    () => window.location.hash.slice(1),
    () => "",
  );

  async function load() {
    setBusy(true);
    try {
      const result = await call(api.POST("/api/v1/cull/client-checklist", { body: { token } }));
      setData(result);
      setSelected(result.items.filter((item) => item.confirmed).map((item) => item.id));
      setStatus("");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Couldn’t load your checklist.");
    } finally {
      setBusy(false);
    }
  }

  async function confirm() {
    if (!data) return;
    setBusy(true);
    try {
      const updated = await call(
        api.POST("/api/v1/cull/client-checklist", {
          body: { token, revision: data.revision, confirmed: selected },
        }),
      );
      setData(updated);
      setStatus("Your selections were sent to the studio.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Couldn’t save your selections.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="bg-paper text-ink min-h-screen px-4 py-8">
      <div className="mx-auto max-w-lg space-y-4">
        <h1 className="font-display text-3xl">Wedding photo checklist</h1>
        {data ? (
          <>
            <h2 className="text-lg font-semibold">{data.title}</h2>
            <p>Confirm the photos you want the studio to prioritise.</p>
            <ul className="space-y-2">
              {data.items.map((item) => (
                <li key={item.id} className="border-line bg-surface rounded-lg border p-3">
                  <label className="flex gap-3">
                    <input
                      type="checkbox"
                      checked={selected.includes(item.id)}
                      onChange={(event) => {
                        const checked = event.target.checked;
                        setSelected((prior) =>
                          checked ? [...prior, item.id] : prior.filter((id) => id !== item.id),
                        );
                      }}
                    />
                    <span>{item.title}</span>
                  </label>
                </li>
              ))}
            </ul>
            <Button disabled={busy || !data.items.length} onClick={() => void confirm()}>
              Save confirmations
            </Button>
          </>
        ) : null}
        {token ? (
          <Button variant="outline" disabled={busy} onClick={() => void load()}>
            {data ? "Reload checklist" : "Open checklist"}
          </Button>
        ) : (
          <p>Open the checklist link shared by your studio.</p>
        )}
        <p role="status">{status}</p>
      </div>
    </main>
  );
}
