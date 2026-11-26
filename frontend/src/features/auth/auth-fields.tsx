"use client";

import { ArrowLeft, Eye, EyeOff, Lock, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { forwardRef, useState, type ComponentProps, type ReactNode } from "react";

import { buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

/** A field's input with a quiet leading icon (and an optional trailing control). */
export function IconInput({
  icon: Icon,
  children,
  trailing,
}: {
  icon: LucideIcon;
  children: ReactNode;
  trailing?: ReactNode;
}) {
  return (
    <div className="relative">
      <Icon
        className="text-ink-muted pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2"
        aria-hidden
      />
      {children}
      {trailing}
    </div>
  );
}

/** Password input with a lock icon and a show/hide toggle. Spreads react-hook-form's register(). */
export const PasswordInput = forwardRef<HTMLInputElement, Omit<ComponentProps<"input">, "type">>(
  function PasswordInput({ id, className, ...props }, ref) {
    const [show, setShow] = useState(false);
    return (
      <IconInput
        icon={Lock}
        trailing={
          <button
            type="button"
            onClick={() => setShow((v) => !v)}
            aria-pressed={show}
            aria-controls={id}
            aria-label={show ? "Hide" : "Show"}
            className="text-ink-muted hover:text-ink focus-visible:ring-burgundy absolute top-1/2 right-1 flex size-9 -translate-y-1/2 items-center justify-center rounded-md outline-none focus-visible:ring-2"
          >
            {show ? <EyeOff className="size-4" aria-hidden /> : <Eye className="size-4" aria-hidden />}
          </button>
        }
      >
        <Input
          ref={ref}
          id={id}
          type={show ? "text" : "password"}
          className={cn("h-11 pr-11 pl-9 sm:h-10", className)}
          {...props}
        />
      </IconInput>
    );
  },
);

/** Google's own "G" in its brand colours (required by Google's sign-in branding rules). */
function GoogleG() {
  return (
    <svg viewBox="0 0 48 48" className="size-5" aria-hidden>
      <path
        fill="#FFC107"
        d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5Z"
      />
      <path
        fill="#FF3D00"
        d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7Z"
      />
      <path
        fill="#4CAF50"
        d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44Z"
      />
      <path
        fill="#1976D2"
        d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5Z"
      />
    </svg>
  );
}

/** "Continue with Google": a full navigation, since the backend redirects to Google and back. */
export function GoogleButton({ label }: { label: string }) {
  return (
    <a
      href="/api/v1/auth/google/start"
      className={cn(buttonVariants({ variant: "outline", size: "lg" }), "w-full gap-2.5")}
    >
      <GoogleG />
      {label}
    </a>
  );
}

/** A quiet icon tile above an auth page's heading (champagne-subtle tile, burgundy icon). */
export function AuthIcon({
  icon: Icon,
  tone = "default",
}: {
  icon: LucideIcon;
  tone?: "default" | "danger";
}) {
  return (
    <span
      className={cn(
        "flex size-12 items-center justify-center rounded-full",
        tone === "danger" ? "bg-danger-subtle" : "bg-champagne-subtle",
      )}
    >
      <Icon className={cn("size-6", tone === "danger" ? "text-danger" : "text-burgundy")} aria-hidden />
    </span>
  );
}

/** "Back to sign in" with an arrow, for the secondary auth pages. */
export function BackToSignIn() {
  return (
    <Link
      href="/login"
      className="text-ink-soft hover:text-ink group inline-flex min-h-11 items-center gap-1.5 text-sm font-medium underline-offset-4 hover:underline sm:min-h-0"
    >
      <ArrowLeft className="size-4 transition-transform group-hover:-translate-x-0.5" aria-hidden />
      Back to sign in
    </Link>
  );
}

/** The thin "or" rule between the Google button and the form. */
export function OrDivider() {
  return (
    <div className="text-ink-muted text-caption flex items-center gap-3" aria-hidden>
      <span className="bg-line h-px flex-1" />
      or
      <span className="bg-line h-px flex-1" />
    </div>
  );
}
