"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { S } from "@/features/studio-data";
import { payWithRazorpay, type Prefill } from "@/features/subscription/razorpay";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

export const subscriptionKeys = {
  all: ["subscription"] as const,
  payments: ["subscription", "payments"] as const,
  quote: (plan: string) => ["subscription", "quote", plan] as const,
};

export function useSubscription() {
  return useQuery({ queryKey: subscriptionKeys.all, queryFn: () => call(api.GET("/api/v1/subscription")) });
}

export function usePlatformPayments(enabled = true) {
  return useQuery({
    queryKey: subscriptionKeys.payments,
    queryFn: () => call(api.GET("/api/v1/subscription/payments")),
    enabled,
  });
}

/** What choosing a plan would do (charge now, start, renewal), computed by the server. */
export function usePlanQuote(planCode: string | null) {
  return useQuery({
    queryKey: subscriptionKeys.quote(planCode ?? ""),
    queryFn: () =>
      call(api.GET("/api/v1/subscription/quote", { params: { query: { plan_code: planCode ?? "" } } })),
    enabled: Boolean(planCode),
    staleTime: 0,
  });
}

/**
 * Chooses a plan: Free applies with no payment; anything else opens Razorpay Checkout for the
 * server-created subscription, and the server verifies the signature before anything changes.
 */
export function useChoosePlan(prefill: Prefill) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (planCode: string): Promise<S["SubscriptionOut"] | null> => {
      const checkout = await call(
        api.POST("/api/v1/subscription/checkout", { body: { plan_code: planCode } }),
      );
      if (!checkout.payment_required) return null;
      const signed = await payWithRazorpay(checkout, prefill);
      return call(api.POST("/api/v1/subscription/verify", { body: signed }));
    },
    onSuccess: (data) => {
      if (data) qc.setQueryData(subscriptionKeys.all, data);
      void qc.invalidateQueries({ queryKey: subscriptionKeys.all });
    },
  });
}

export function useBuyPack(prefill: Prefill) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (packCode: string) => {
      const checkout = await call(
        api.POST("/api/v1/subscription/ai-packs/checkout", { body: { pack_code: packCode } }),
      );
      const signed = await payWithRazorpay(checkout, prefill);
      return call(api.POST("/api/v1/subscription/verify", { body: signed }));
    },
    onSuccess: (data) => {
      qc.setQueryData(subscriptionKeys.all, data);
      void qc.invalidateQueries({ queryKey: subscriptionKeys.payments });
    },
  });
}

export function useCancelRenewal() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => call(api.POST("/api/v1/subscription/cancel")),
    onSuccess: (data) => qc.setQueryData(subscriptionKeys.all, data),
  });
}

/** Dismissing the Razorpay window isn't an error worth showing. */
export function isDismissed(e: unknown): boolean {
  return e instanceof Error && e.message === "dismissed";
}
