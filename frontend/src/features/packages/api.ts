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
