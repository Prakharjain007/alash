"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

export const crmKeys = {
  tasks: (filter: TaskFilter) => ["tasks", filter] as const,
  allTasks: ["tasks"] as const,
  leads: ["leads"] as const,
  notifications: ["notifications"] as const,
};

export type TaskFilter = { include_done?: boolean; client_id?: string; order_id?: string };

export function useTasks(filter: TaskFilter, enabled = true) {
  return useQuery({
    queryKey: crmKeys.tasks(filter),
    queryFn: () => call(api.GET("/api/v1/tasks", { params: { query: filter } })),
    enabled,
  });
}

export function useSaveTask() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id?: string; body: S["TaskIn"] }) =>
      id
        ? call(api.PUT("/api/v1/tasks/{task_id}", { params: { path: { task_id: id } }, body }))
        : call(api.POST("/api/v1/tasks", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: crmKeys.allTasks }),
  });
}

export function useDeleteTask() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      call(api.DELETE("/api/v1/tasks/{task_id}", { params: { path: { task_id: id } } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: crmKeys.allTasks }),
  });
}

export function useLeads(enabled = true) {
  return useQuery({ queryKey: crmKeys.leads, enabled, queryFn: () => call(api.GET("/api/v1/leads")) });
}

export function useUpdateLead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, status }: { id: string; status: S["LeadUpdate"]["status"] }) =>
      call(api.PATCH("/api/v1/leads/{lead_id}", { params: { path: { lead_id: id } }, body: { status } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: crmKeys.leads }),
  });
}

export function useConvertLead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      call(api.POST("/api/v1/leads/{lead_id}/convert", { params: { path: { lead_id: id } } })),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: crmKeys.leads });
      void qc.invalidateQueries({ queryKey: ["clients"] });
    },
  });
}

export function useNotifications() {
  return useQuery({
    queryKey: crmKeys.notifications,
    queryFn: () => call(api.GET("/api/v1/notifications")),
    refetchInterval: 60_000,
    refetchOnWindowFocus: true,
  });
}

export function useMarkRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id?: string) =>
      id
        ? call(
            api.POST("/api/v1/notifications/{notification_id}/read", {
              params: { path: { notification_id: id } },
            }),
          )
        : call(api.POST("/api/v1/notifications/read")),
    onSuccess: () => qc.invalidateQueries({ queryKey: crmKeys.notifications }),
  });
}
