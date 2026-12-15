"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";
import { DateTimePicker } from "@/components/shared/date-picker";

type Shot = components["schemas"]["ChecklistItem"];

export function ShotChecklist({ orderId }: { orderId: string }) {
  // Read once per mount: "overdue" doesn't need to tick while the panel is open.
  const [now] = useState(() => Date.now());
  const params = { path: { order_id: orderId } };
  const queryKey = ["booking-shot-checklist", orderId];
  const list = useQuery({
    queryKey,
    queryFn: () => call(api.GET("/api/v1/cull/studio/{order_id}/checklist", { params })),
    refetchInterval: 8000,
  });
  const data = list.data;
  const items = data?.items ?? [];
  const [title, setTitle] = useState("");
  const [crew, setCrew] = useState("");
  const [due, setDue] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function save(items: Shot[]) {
    if (!list.data) return false;
    setBusy(true);
    setNotice("");
    try {
      await call(
        api.POST("/api/v1/cull/studio/{order_id}/checklist", {
          params,
          body: { revision: list.data.revision, items },
        }),
      );
      await list.refetch();
      return true;
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Couldn’t save the checklist.");
      await list.refetch();
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function copyLink() {
    setBusy(true);
    try {
      const link = await call(api.POST("/api/v1/cull/studio/{order_id}/checklist-link", { params }));
      const url = new URL("/photo-checklist", window.location.origin);
      url.hash = link.token;
      try {
        await navigator.clipboard.writeText(url.href);
        setNotice("Couple’s review link copied. It expires in seven days.");
      } catch {
        setNotice(url.href);
      }
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Couldn’t create a review link.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <details className="border-line bg-surface rounded-lg border p-4">
      <summary className="text-ink cursor-pointer font-medium">Wedding photo checklist</summary>
      {list.isPending ? <p role="status">Loading coverage…</p> : null}
      {list.isError ? (
        <p role="alert">
          Couldn’t load coverage.{" "}
          <Button variant="outline" onClick={() => void list.refetch()}>
            Retry
          </Button>
        </p>
      ) : null}
      {data ? (
        <div className="mt-3 space-y-3">
          <p className="text-ink-muted text-sm">
            {items.filter((item) => item.captured).length} of {items.length} shots confirmed captured
          </p>
          <ul className="space-y-2">
            {items.map((item) => {
              const overdue = item.due && Date.parse(item.due) < now && !item.captured;
              return (
                <li key={item.id} className="border-line grid gap-2 rounded-md border p-3">
                  <strong>{item.title}</strong>
                  <p className="text-ink-muted text-sm">
                    {[
                      item.function,
                      item.crew,
                      item.due && new Date(item.due).toLocaleString(),
                      overdue ? "Overdue" : null,
                      item.confirmed_by_couple ? "Couple confirmed" : null,
                      item.selected ? "In Final Selection" : null,
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={busy}
                      onClick={() =>
                        void save(
                          items.map((shot) =>
                            shot.id === item.id
                              ? {
                                  ...shot,
                                  captured: !shot.captured,
                                  selected: shot.captured ? false : shot.selected,
                                }
                              : shot,
                          ),
                        )
                      }
                    >
                      {item.captured ? "Reopen coverage" : "Mark captured"}
                    </Button>
                    {!item.confirmed_by_studio ? (
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={busy}
                        onClick={() =>
                          void save(
                            items.map((shot) =>
                              shot.id === item.id ? { ...shot, confirmed_by_studio: true } : shot,
                            ),
                          )
                        }
                      >
                        Confirm requirement
                      </Button>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ul>
          <form
            className="grid gap-2 sm:grid-cols-3"
            onSubmit={async (event) => {
              event.preventDefault();
              if (!title.trim()) return;
              if (
                await save([
                  ...items,
                  {
                    id: crypto.randomUUID(),
                    title: title.trim(),
                    crew: crew.trim(),
                    due: due ? new Date(due).toISOString() : null,
                    function: "",
                    confirmed_by_studio: false,
                    confirmed_by_couple: false,
                    captured: false,
                    selected: false,
                  },
                ])
              ) {
                setTitle("");
                setCrew("");
                setDue("");
              }
            }}
          >
            <Input
              aria-label="Required shot"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              placeholder="Required shot"
              maxLength={160}
              required
            />
            <Input
              aria-label="Assigned crew"
              value={crew}
              onChange={(event) => setCrew(event.target.value)}
              placeholder="Assigned crew"
              maxLength={120}
            />
            <DateTimePicker
              id="shot-review-deadline"
              aria-label="Review deadline"
              timeLabel="Review deadline time"
              value={due}
              onChange={setDue}
            />
            <Button size="sm" type="submit" disabled={busy}>
              Add shot
            </Button>
          </form>
          <Button
            size="sm"
            variant="outline"
            disabled={busy || !items.length}
            onClick={() => void copyLink()}
          >
            Create couple review link
          </Button>
          <p role="status" className="text-ink-muted text-sm break-all">
            {notice}
          </p>
        </div>
      ) : null}
    </details>
  );
}
