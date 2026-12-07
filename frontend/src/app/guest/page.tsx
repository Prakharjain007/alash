"use client";

import { ScanFace } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

/** Guests who typed the short link enter the 6-digit event code from the venue poster. */
export default function GuestCodePage() {
  const router = useRouter();
  const [code, setCode] = useState("");
  return (
    <main
      id="main"
      tabIndex={-1}
      className="bg-paper text-ink flex min-h-dvh items-center justify-center px-4 py-10"
    >
      <form
        className="border-line bg-surface shadow-card w-full max-w-sm space-y-6 rounded-2xl border p-6 sm:p-8"
        onSubmit={(e) => {
          e.preventDefault();
          router.push(`/guest/${code.trim()}`);
        }}
      >
        <div className="space-y-3 text-center">
          <span className="bg-champagne-subtle text-burgundy mx-auto flex size-12 items-center justify-center rounded-full">
            <ScanFace className="size-6" aria-hidden />
          </span>
          <h1 className="text-title font-semibold">Find your photos</h1>
          <p className="text-ink-soft text-sm">
            Type the code from the poster at the venue. Next you&apos;ll agree to how your selfie is used and
            take one selfie. No app, no sign-up.
          </p>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="event-code">Event code from the poster</Label>
          <Input
            id="event-code"
            inputMode="numeric"
            autoComplete="off"
            maxLength={12}
            value={code}
            className="h-14 text-center text-2xl tracking-[0.3em] tabular-nums"
            onChange={(e) => setCode(e.target.value.replace(/\s/g, ""))}
          />
        </div>
        <Button type="submit" className="h-12 w-full text-base" disabled={code.length < 4}>
          Continue
        </Button>
      </form>
    </main>
  );
}
