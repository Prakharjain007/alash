"use client";

import type { S } from "@/features/studio-data";

type RazorpayResponse = {
  razorpay_payment_id: string;
  razorpay_signature: string;
  razorpay_subscription_id?: string;
  razorpay_order_id?: string;
};

type RazorpayInstance = {
  open: () => void;
  on: (event: string, cb: (r: { error?: { description?: string } }) => void) => void;
};
type RazorpayCtor = new (options: Record<string, unknown>) => RazorpayInstance;

let loading: Promise<RazorpayCtor> | null = null;

/** Loads Razorpay Checkout on demand (only when a studio clicks Pay). */
function loadCheckout(): Promise<RazorpayCtor> {
  loading ??= new Promise<RazorpayCtor>((resolve, reject) => {
    const existing = (window as unknown as { Razorpay?: RazorpayCtor }).Razorpay;
    if (existing) return resolve(existing);
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.async = true;
    script.onload = () => resolve((window as unknown as { Razorpay: RazorpayCtor }).Razorpay);
    script.onerror = () => {
      loading = null;
      reject(new Error("Couldn't load the payment window. Check your connection."));
    };
    document.body.appendChild(script);
  });
  return loading;
}

/**
 * Opens Razorpay Checkout for a server-created order or subscription (ADR 0011).
 * Resolves with the signed response, which the server verifies before anything changes.
 */
export type Prefill = { name?: string | null; email?: string | null; contact?: string | null };

export async function payWithRazorpay(
  checkout: S["CheckoutOut"],
  prefill: Prefill,
): Promise<RazorpayResponse> {
  if (!checkout.key_id) throw new Error("Payments aren't set up yet.");
  const Razorpay = await loadCheckout();
  return new Promise((resolve, reject) => {
    const rzp = new Razorpay({
      key: checkout.key_id,
      name: checkout.name,
      order_id: checkout.order_id ?? undefined,
      subscription_id: checkout.subscription_id ?? undefined,
      amount: checkout.amount_paise ?? undefined,
      currency: "INR",
      prefill,
      theme: { color: "#351019" }, // oxblood (tokens can't reach the Razorpay iframe)
      handler: (response: RazorpayResponse) => resolve(response),
      modal: { ondismiss: () => reject(new Error("dismissed")) },
    });
    rzp.on("payment.failed", (r) => reject(new Error(r.error?.description ?? "The payment failed.")));
    rzp.open();
  });
}
