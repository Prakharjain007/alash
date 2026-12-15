"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

export const packageKeys = { all: ["packages"] as const };

/** The studio's premade packages (Settings, Packages), in their saved order. */
export function usePackages(enabled = true) {
  return useQuery({
    queryKey: packageKeys.all,
    queryFn: () => call(api.GET("/api/v1/packages")),
    enabled,
  });
}

export function useSavePackage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id?: string; body: S["PackageIn"] }) =>
      id
        ? call(api.PUT("/api/v1/packages/{package_id}", { params: { path: { package_id: id } }, body }))
        : call(api.POST("/api/v1/packages", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: packageKeys.all }),
  });
}

export function useRemovePackage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      call(api.DELETE("/api/v1/packages/{package_id}", { params: { path: { package_id: id } } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: packageKeys.all }),
  });
}

export const serviceKeys = { all: ["services"] as const };

/** The studio's price list (Settings, Services and rates): services, deliverables and add-ons with cost and price. */
export function useServices(enabled = true) {
  return useQuery({
    queryKey: serviceKeys.all,
    queryFn: () => call(api.GET("/api/v1/services")),
    enabled,
  });
}

export function useSaveService() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id?: string; body: S["ServiceIn"] }) =>
      id
        ? call(api.PUT("/api/v1/services/{service_id}", { params: { path: { service_id: id } }, body }))
        : call(api.POST("/api/v1/services", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: serviceKeys.all }),
  });
}

export function useRemoveService() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      call(api.DELETE("/api/v1/services/{service_id}", { params: { path: { service_id: id } } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: serviceKeys.all }),
  });
}

/**
 * What a quotation costs the studio, from the price list (matched by name, ignoring case): every
 * program's services, the deliverables, complimentary items and the add-ons the family chose.
 * Null when nothing on the quotation has a cost on the price list.
 */
export function quoteCost(
  content: S["QuoteContent"],
  services: S["ServiceOut"][] | undefined,
): { costPaise: number; matched: number } | null {
  const cost = new Map(
    (services ?? [])
      .filter((s) => s.cost_paise !== null)
      .map((s) => [s.name.trim().toLowerCase(), s.cost_paise!]),
  );
  if (cost.size === 0) return null;
  let total = 0;
  let matched = 0;
  const add = (name: string, count: number) => {
    const each = cost.get(name.trim().toLowerCase());
    if (each === undefined) return;
    total += each * count;
    matched += 1;
  };
  for (const p of content.programs ?? []) for (const s of p.services ?? []) add(s.name, s.count ?? 1);
  for (const d of content.deliverables ?? []) add(d.name, d.count ?? 1);
  for (const d of content.complimentary ?? []) add(d.name, d.count ?? 1);
  for (const a of content.add_ons ?? []) if (a.included) add(a.name, a.quantity ?? 1);
  return matched ? { costPaise: total, matched } : null;
}
