"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { PRODUCT_NAME } from "@/lib/brand";

/** Top-right link that swaps between sign-up and sign-in; hidden on the other auth pages. */
export function AuthSwitch() {
  const path = usePathname();
  const onRegister = path === "/register";
  if (!onRegister && path !== "/login") return null;
  return (
    <p className="text-ink-soft text-sm whitespace-nowrap">
      {/* Phones show just the link, so the brand and the link fit on one line. */}
      <span className="hidden sm:inline">
        {onRegister ? "Already have an account? " : `New to ${PRODUCT_NAME}? `}
      </span>
      <Link
        href={onRegister ? "/login" : "/register"}
        className="text-ink hover:text-burgundy font-medium underline underline-offset-4"
      >
        {onRegister ? "Sign in" : "Create an account"}
      </Link>
    </p>
  );
}
