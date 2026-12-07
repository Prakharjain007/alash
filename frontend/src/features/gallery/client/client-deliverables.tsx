"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

/**
 * For the family in the gallery: progress on what the studio chose to show. Kept apart from the
 * studio's deliverables editor so the public gallery doesn't load the editor's forms and calendar.
 */
export function ClientDeliverables({ code }: { code: string }) {
  const q = useQuery({
    queryKey: ["g", code, "deliverables"],
    queryFn: () => call(api.GET("/api/v1/g/{code}/deliverables", { params: { path: { code } } })),
    retry: false,
  });
  if (!q.data?.length) return null;
  return (
    <section aria-labelledby="progress" className="mb-6 space-y-3 px-3 sm:px-0">
      <h2 id="progress" className="font-display text-2xl font-semibold">
        Your album and films
      </h2>
      <ul className="grid gap-3 sm:grid-cols-2">
        {q.data.map((d) => (
          <li
            key={d.name}
            className="space-y-1 rounded-2xl border border-[var(--g-line)] bg-[var(--g-surface)] p-4"
          >
            <div className="flex items-center justify-between gap-2">
              <p className="font-medium">{d.name}</p>
              <span
                className={cn(
                  "rounded-full px-2.5 py-0.5 text-xs font-medium",
                  d.status === "delivered" || d.status === "ready"
                    ? "bg-[var(--g-accent)] text-[var(--g-on-accent)]"
                    : "bg-[var(--g-tint)]",
                )}
              >
                {d.status_label}
              </span>
            </div>
            {d.due_on && d.status !== "delivered" ? (
              <p className="text-sm text-[var(--g-soft)]">Expected by {formatDate(d.due_on)}</p>
            ) : null}
            {d.note ? <p className="text-sm text-[var(--g-soft)]">{d.note}</p> : null}
            {d.link ? (
              <a
                href={d.link}
                target="_blank"
                rel="noopener noreferrer"
                className="text-sm underline underline-offset-4"
              >
                Open
              </a>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
