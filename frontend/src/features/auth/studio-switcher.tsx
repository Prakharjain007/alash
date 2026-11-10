"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useId } from "react";

import { useMe } from "@/features/auth/me-context";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

/** Lets someone who belongs to more than one studio switch between them. Hidden for single-studio users. */
export function StudioSwitcher() {
  const me = useMe();
  const id = useId();
  const qc = useQueryClient();
  const router = useRouter();
  const studios = useQuery({
    queryKey: ["studios", "mine"],
    queryFn: () => call(api.GET("/api/v1/studios/mine")),
    staleTime: 5 * 60_000,
  });
  const change = useMutation({
    mutationFn: (studioId: string) =>
      call(api.PUT("/api/v1/auth/active-studio", { body: { studio_id: studioId } })),
    // Drop every cached query so nothing from the previous studio can show, then reload server data.
    onSuccess: () => {
      qc.clear();
      router.replace("/dashboard");
      router.refresh();
    },
  });

  const list = studios.data ?? [];
  if (list.length < 2) return null;

  return (
    <div className="pl-3">
      <label htmlFor={id} className="text-paper/70 text-caption">
        Switch studio
      </label>
      <select
        id={id}
        value={me.active_studio?.id ?? ""}
        disabled={change.isPending}
        onChange={(e) => change.mutate(e.target.value)}
        className="text-paper focus-visible:ring-champagne mt-1 h-9 w-full rounded-lg border border-white/15 bg-white/5 px-2 text-sm focus-visible:ring-2 focus-visible:outline-none disabled:opacity-60"
      >
        {list.map((s) => (
          <option key={s.id} value={s.id} className="text-ink">
            {s.name} ({s.role})
          </option>
        ))}
      </select>
      {change.error ? (
        <p role="alert" className="text-champagne text-caption mt-1">
          {change.error.message}
        </p>
      ) : null}
    </div>
  );
}
