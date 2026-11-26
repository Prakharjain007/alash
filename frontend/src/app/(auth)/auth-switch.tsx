"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { PRODUCT_NAME } from "@/lib/brand";

/** The one link between sign-in and sign-up, at the foot of the form card; hidden on other auth pages. */
export function AuthSwitch() {
  const path = usePathname();
  const onRegister = path === "/register";
  if (!onRegister && path !== "/login") return null;
  return (
    <p className="border-line text-ink-soft mt-6 flex flex-wrap items-center justify-center gap-x-1.5 border-t pt-5 text-sm">
      {onRegister ? "Already have an account?" : `New to ${PRODUCT_NAME}?`}
      <Link
        href={onRegister ? "/login" : "/register"}
        className="text-ink hover:text-burgundy group inline-flex min-h-11 items-center gap-1 font-medium underline-offset-4 hover:underline sm:min-h-0"
      >
        {onRegister ? "Sign in" : "Create an account"}
        <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
      </Link>
    </p>
  );
}
