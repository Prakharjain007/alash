"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Camera,
  Check,
  Download,
  Images,
  MessageCircle,
  RefreshCw,
  ScanSearch,
  ShieldCheck,
  X,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { PoweredBy } from "@/components/layout/brand";
import { StudioLinkIcons } from "@/components/shared/studio-links";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";
import { PhoneInput } from "@/components/shared/phone-input";
import { isMobile, toE164 } from "@/lib/phone";
import { RegionProvider, useRegion } from "@/lib/region";

import {
  ClientBackdrop,
  ClientLabel,
  EnquireButton,
  FollowCard,
  PrivateNote,
  ReviewCard,
  TAP,
  themeStyle,
  useInstagramPrompt,
} from "../gallery/client/shared";
import { loadLandmarker, readFrame, snapshot } from "./liveness";
import { PART_SIZE, saveAll } from "./save-all";
import { advance, foundMessage, PROMPT, START, uploadProblem, type CheckState } from "./liveness-steps";

type Event = S["GuestEvent"];
type Photo = S["GuestPhoto"];

const message = (e: unknown, fallback: string) => (e instanceof ApiError ? e.message : fallback);

/** Matching two selfies takes seconds; past this the connection has likely dropped. */
const MATCH_TIMEOUT_MS = 60_000;

const photosQuery = (code: string) => ({
  queryKey: ["guest", code, "photos"],
  queryFn: () =>
    call(api.GET("/api/v1/guest/{guest_code}/photos", { params: { path: { guest_code: code } } })),
});

/** The progress steps; "Your details" only when the studio asks for any. */
function stepsFor(event: Event | undefined): string[] {
  return ["Agree", ...(event?.details ? ["Your details"] : []), "Selfie", "Your photos"];
}

/** Outline-style links on the themed guest pages. */
const THEMED_OUTLINE = "border-[var(--g-line)] bg-transparent text-current hover:bg-[var(--g-tint)]";

/** Where the guest is in the flow: consent → selfie + blink → results. Sign-in comes later, only to send or save. */
function Steps({ current, steps }: { current: number; steps: string[] }) {
  return (
    <nav aria-label="Progress" className="space-y-2">
      <p className="text-caption text-[var(--g-soft)]">
        Step {current + 1} of {steps.length}:{" "}
        <span className="font-medium text-[var(--g-ink)]">{steps[current]}</span>
      </p>
      <ol className={cn("grid gap-1.5", steps.length === 4 ? "grid-cols-4" : "grid-cols-3")}>
        {steps.map((label, i) => (
          <li key={label} aria-current={i === current ? "step" : undefined}>
            <span
              className={cn(
                "block h-1 rounded-full",
                i <= current ? "bg-[var(--g-accent)]" : "bg-[var(--g-tint)]",
              )}
            />
            <span className="sr-only">
              {label}
              {i < current ? " (done)" : ""}
            </span>
          </li>
        ))}
      </ol>
    </nav>
  );
}

function Shell({ event, step, children }: { event?: Event; step?: number; children: React.ReactNode }) {
  return (
    <div
      className={cn(
        "relative isolate min-h-dvh text-[var(--g-ink)]",
        // Text boxes stay light with dark text on every theme, so typing is always readable.
        "[&_input[data-slot=input]]:text-ink",
        // Main actions take the event's accent; outline buttons sit on the theme.
        "[&_[data-slot=button][data-variant=default]]:bg-[var(--g-accent)] [&_[data-slot=button][data-variant=default]]:bg-none [&_[data-slot=button][data-variant=default]]:text-[var(--g-on-accent)]",
        "[&_[data-slot=button][data-variant=outline]]:border-[var(--g-line)] [&_[data-slot=button][data-variant=outline]]:bg-transparent [&_[data-slot=button][data-variant=outline]]:text-current",
      )}
      style={themeStyle(event?.theme)}
    >
      <ClientBackdrop />
      <header className="mx-auto flex max-w-3xl flex-col items-center gap-3 px-4 pt-7 sm:px-6">
        {event ? (
          <>
            {event.studio_logo_url ? (
              // eslint-disable-next-line @next/next/no-img-element -- signed logo URL
              <img
                decoding="async"
                src={event.studio_logo_url}
                alt={event.studio_name}
                className="h-12 max-w-[60%] object-contain"
              />
            ) : (
              <p className="text-subsection font-semibold">{event.studio_name}</p>
            )}
            <StudioLinkIcons
              studioName={event.studio_name}
              links={event.studio_links}
              className="justify-center"
            />
          </>
        ) : (
          <div className="h-12" />
        )}
      </header>
      <main id="main" className="mx-auto max-w-3xl space-y-6 px-4 pt-6 pb-28 sm:px-6">
        {step !== undefined ? <Steps current={step} steps={stepsFor(event)} /> : null}
        {children}
        <PrivateNote>Your selfie is deleted right after matching</PrivateNote>
        <PoweredBy className="text-[var(--g-soft)]" whiteLabel={event?.white_label} />
      </main>
    </div>
  );
}

/**
 * WhatsApp code or Google. Asked only when a guest wants their photos sent to WhatsApp or saved all at
 * once (owner decision 2026-11-26); searching needs no sign-in. Signing in keeps the matches found.
 */
function SignInForm({ code, event, onDone }: { code: string; event: Event; onDone: () => void }) {
  const region = useRegion();
  const qc = useQueryClient();
  const [phone, setPhone] = useState("");
  const [name, setName] = useState("");
  const [otp, setOtp] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function send(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await call(
        api.POST("/api/v1/guest/{guest_code}/otp", {
          params: { path: { guest_code: code } },
          body: { phone: toE164(phone, region) },
        }),
      );
      setSent(true);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? (Object.values(err.fieldErrors())[0] ?? err.message)
          : "Couldn't send the code.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function verify(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await call(
        api.POST("/api/v1/guest/{guest_code}/verify", {
          params: { path: { guest_code: code } },
          body: { phone: toE164(phone, region), code: otp, name: name || null },
        }),
      );
      await qc.invalidateQueries({ queryKey: ["guest", code] });
      onDone();
    } catch (err) {
      setError(message(err, "Couldn't check the code."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      {!event.whatsapp_enabled ? (
        // Until WhatsApp is set up, guests sign in with Google only.
        <div className="space-y-4">
          {event.google_enabled ? (
            <a
              href={`/api/v1/guest/${code}/google`}
              className={cn(buttonVariants(), "h-12 w-full text-base")}
            >
              Continue with Google
            </a>
          ) : (
            <p className="text-sm text-[var(--g-soft)]">
              Sign-in isn&apos;t available right now. Ask {event.studio_name} for your photos.
            </p>
          )}
        </div>
      ) : !sent ? (
        <form onSubmit={send} className="space-y-4">
          <div>
            <Label htmlFor="g-name">Your name</Label>
            <Input
              id="g-name"
              autoComplete="name"
              className="mt-1.5 h-12"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div>
            <Label required htmlFor="g-phone">
              WhatsApp number
            </Label>
            <PhoneInput
              id="g-phone"
              className="mt-1.5"
              required
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </div>
          {error ? (
            <p role="alert" className="text-danger text-sm">
              {error}
            </p>
          ) : null}
          <Button type="submit" className="h-12 w-full text-base" disabled={busy || !isMobile(phone, region)}>
            {busy ? "Sending…" : "Send code on WhatsApp"}
          </Button>
          {event.google_enabled ? (
            <>
              <p className="text-caption text-center text-[var(--g-soft)]">or</p>
              <a
                href={`/api/v1/guest/${code}/google`}
                className={cn(
                  buttonVariants({ variant: "outline" }),
                  THEMED_OUTLINE,
                  "h-12 w-full text-base",
                )}
              >
                Continue with Google
              </a>
            </>
          ) : null}
        </form>
      ) : (
        <form onSubmit={verify} className="space-y-4">
          <p className="text-sm text-[var(--g-soft)]">
            We sent a 6-digit code to <span className="font-medium text-[var(--g-ink)]">{phone}</span> on
            WhatsApp.
          </p>
          <div>
            <Label htmlFor="g-otp">Code</Label>
            <Input
              id="g-otp"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              autoFocus
              className="mt-1.5 h-14 text-center text-2xl tracking-[0.4em] tabular-nums"
              value={otp}
              onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
            />
          </div>
          {error ? (
            <p role="alert" className="text-danger text-sm">
              {error}
            </p>
          ) : null}
          <Button type="submit" className="h-12 w-full text-base" disabled={busy || otp.length !== 6}>
            {busy ? "Checking…" : "Continue"}
          </Button>
          <Button
            type="button"
            variant="ghost"
            className={cn(TAP, "w-full")}
            onClick={() => {
              setSent(false);
              setOtp("");
            }}
          >
            Use a different number
          </Button>
        </form>
      )}
    </div>
  );
}

function Consent({ code, event }: { code: string; event: Event }) {
  const qc = useQueryClient();
  const [agree, setAgree] = useState(false);
  const [busy, setBusy] = useState(false);
  async function accept() {
    setBusy(true);
    try {
      await call(
        api.POST("/api/v1/guest/{guest_code}/consent", {
          params: { path: { guest_code: code } },
          body: { accept: true },
        }),
      );
      await qc.invalidateQueries({ queryKey: ["guest", code] });
    } catch (e) {
      toast.error(message(e, "Couldn't save your consent."));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section aria-labelledby="consent-title" className="max-w-xl space-y-5">
      <div className="space-y-2">
        <ClientLabel>Find your photos</ClientLabel>
        <h1 id="consent-title" className="text-title font-semibold text-balance">
          {event.title}
        </h1>
        <p className="text-[var(--g-soft)]">
          Take a selfie and see every photo you&apos;re in. No app and no sign-up.
        </p>
      </div>
      <ol className="grid gap-2 sm:grid-cols-3">
        {[
          { icon: ShieldCheck, text: "Agree below" },
          { icon: Camera, text: "Take one selfie" },
          { icon: Images, text: "See your photos" },
        ].map(({ icon: Icon, text }) => (
          <li
            key={text}
            className="flex items-center gap-3 rounded-xl bg-[var(--g-tint)] px-3 py-2.5 text-sm font-medium"
          >
            <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-[var(--g-accent)] text-[var(--g-on-accent)]">
              <Icon className="size-4.5" aria-hidden />
            </span>
            {text}
          </li>
        ))}
      </ol>
      <div className="rounded-lg border border-[var(--g-line)] bg-[var(--g-surface)] p-5">
        <ul className="list-disc space-y-3 pl-5 text-sm leading-relaxed text-[var(--g-soft)]">
          <li>
            {event.studio_name} uses your selfie only to find you in the photos from {event.title}.
          </li>
          <li>
            We check that it&apos;s a live person by asking you to blink and turn your head. This happens on
            your phone.
          </li>
          <li>Your two selfies are deleted as soon as the search finishes. They are never saved.</li>
          <li>
            We keep the list of photos you&apos;re in until the gallery expires, then delete it. If you later
            sign in to get your photos on WhatsApp, we keep your name and number until then too.
          </li>
          <li>You can delete everything about you at any time with &ldquo;Forget me&rdquo;.</li>
        </ul>
        <p className="mt-4 text-sm text-[var(--g-soft)]">
          Read the full{" "}
          <Link href="/privacy" target="_blank" rel="noreferrer" className="underline underline-offset-4">
            privacy policy
          </Link>
          .
        </p>
      </div>
      <label
        className={cn(
          "flex cursor-pointer items-start gap-3 rounded-lg border bg-[var(--g-surface)] p-4",
          agree ? "border-[var(--g-accent)]" : "border-[var(--g-line)]",
        )}
      >
        <input
          type="checkbox"
          className="accent-ink mt-0.5 size-5 shrink-0"
          checked={agree}
          onChange={(e) => setAgree(e.target.checked)}
        />
        <span>I agree to {event.studio_name} using my selfie this way to find my photos.</span>
      </label>
      <Button className="h-12 w-full text-base sm:w-auto sm:px-6" disabled={!agree || busy} onClick={accept}>
        {busy ? "Saving…" : "Agree and continue"}
      </Button>
    </section>
  );
}

type Ask = S["GuestDetailsAsk"]["name"];

function AskLabel({ htmlFor, ask, children }: { htmlFor: string; ask: Ask; children: React.ReactNode }) {
  return (
    <Label htmlFor={htmlFor} required={ask === "required"}>
      {children}
      {ask === "optional" ? <span className="font-normal text-[var(--g-soft)]"> (optional)</span> : null}
    </Label>
  );
}

/**
 * The details the studio asks for (owner decision 2026-11-29), after consent and before the search.
 * A required mobile is confirmed with a WhatsApp code first; the other fields are just typed. Only
 * the fields asked are sent, and the guest's own tick says whether the studio may contact them.
 */
function DetailsForm({ code, event }: { code: string; event: Event }) {
  const region = useRegion();
  const qc = useQueryClient();
  const ask = event.details!;
  const verifyFirst = ask.mobile === "required" && event.whatsapp_enabled && !event.phone_verified;
  const typedMobile = ask.mobile !== "off" && !event.phone_verified;
  const nothingRequired = ![ask.name, ask.mobile, ask.email].includes("required");
  const [name, setName] = useState(event.name ?? "");
  const [mobile, setMobile] = useState("");
  const [email, setEmail] = useState("");
  const [mayContact, setMayContact] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(skip: boolean) {
    setBusy(true);
    setError(null);
    try {
      await call(
        api.POST("/api/v1/guest/{guest_code}/details", {
          params: { path: { guest_code: code } },
          body: skip
            ? { may_contact: false }
            : {
                name: ask.name !== "off" ? name.trim() || null : null,
                mobile: typedMobile && mobile ? toE164(mobile, region) : null,
                email: ask.email !== "off" ? email.trim() || null : null,
                may_contact: mayContact,
              },
        }),
      );
      await qc.invalidateQueries({ queryKey: ["guest", code] });
    } catch (err) {
      setError(
        err instanceof ApiError
          ? (Object.values(err.fieldErrors())[0] ?? err.message)
          : "Couldn't save your details.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="details-title" className="max-w-xl space-y-5">
      <div className="space-y-2">
        <h1 id="details-title" className="text-title font-semibold text-balance">
          A few details for {event.studio_name}
        </h1>
        <p className="text-[var(--g-soft)]">
          {verifyFirst
            ? "First confirm your WhatsApp number with a code. Then take your selfie."
            : "So the studio knows who found their photos. Then take your selfie."}
        </p>
      </div>
      <div className="rounded-lg border border-[var(--g-line)] bg-[var(--g-surface)] p-5">
        {verifyFirst ? (
          // The code sign-in, without Google: a Google account doesn't confirm a mobile number.
          <SignInForm code={code} event={{ ...event, google_enabled: false }} onDone={() => undefined} />
        ) : (
          <form
            noValidate
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              void save(false);
            }}
          >
            {ask.name !== "off" ? (
              <div>
                <AskLabel htmlFor="gd-name" ask={ask.name}>
                  Your name
                </AskLabel>
                <Input
                  id="gd-name"
                  autoComplete="name"
                  className="mt-1.5 h-12"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>
            ) : null}
            {typedMobile ? (
              <div>
                <AskLabel htmlFor="gd-mobile" ask={ask.mobile}>
                  Mobile number
                </AskLabel>
                <PhoneInput
                  id="gd-mobile"
                  className="mt-1.5"
                  value={mobile}
                  onChange={(e) => setMobile(e.target.value)}
                />
              </div>
            ) : null}
            {ask.email !== "off" ? (
              <div>
                <AskLabel htmlFor="gd-email" ask={ask.email}>
                  Email
                </AskLabel>
                <Input
                  id="gd-email"
                  type="email"
                  autoComplete="email"
                  className="mt-1.5 h-12"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
            ) : null}
            <label className="flex cursor-pointer items-start gap-3 text-sm">
              <input
                type="checkbox"
                className="accent-ink mt-0.5 size-5 shrink-0"
                checked={mayContact}
                onChange={(e) => setMayContact(e.target.checked)}
              />
              <span>{event.studio_name} may contact me about their work.</span>
            </label>
            {error ? (
              <p role="alert" className="text-danger text-sm">
                {error}
              </p>
            ) : null}
            <div className="flex flex-col gap-2 sm:flex-row">
              <Button type="submit" className="h-12 text-base sm:px-6" disabled={busy}>
                {busy ? "Saving…" : "Continue"}
              </Button>
              {nothingRequired ? (
                <Button
                  type="button"
                  variant="ghost"
                  className={TAP}
                  disabled={busy}
                  onClick={() => save(true)}
                >
                  Skip
                </Button>
              ) : null}
            </div>
            <p className="text-caption text-[var(--g-soft)]">
              Kept until the gallery expires, then deleted with everything else about you.
            </p>
          </form>
        )}
      </div>
    </section>
  );
}

type CameraState = "idle" | "loading" | "running" | "uploading" | "error";

/** What went wrong starting the camera, in words a guest can act on. */
function cameraProblem(e: unknown): string {
  if (typeof window !== "undefined" && (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia))
    return "The camera only works on a secure link. Open the exact link or QR code the studio shared (it starts with https).";
  const name = e instanceof DOMException ? e.name : "";
  if (name === "NotAllowedError" || name === "SecurityError")
    return "Camera access is blocked. Tap the camera or lock icon next to the web address, allow the camera, then try again.";
  if (name === "NotFoundError" || name === "OverconstrainedError")
    return "No camera was found on this device.";
  if (name === "NotReadableError" || name === "AbortError")
    return "Your camera is in use by another app. Close it, then try again.";
  return "Couldn't start the camera check. Check your internet connection and try again.";
}

function SelfieCheck({
  code,
  onDone,
  onCancel,
}: {
  code: string;
  onDone: (found: number) => void;
  /** Back to the photos already found (when retaking). */
  onCancel?: () => void;
}) {
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const frame = useRef<number>(0);
  const [state, setState] = useState<CameraState>("idle");
  const [check, setCheck] = useState<CheckState>(START);
  const [error, setError] = useState<string | null>(null);

  const stop = useCallback(() => {
    cancelAnimationFrame(frame.current);
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
  }, []);
  useEffect(() => stop, [stop]);
  // Fetch the on-device face model while the guest reads the steps, so the camera starts faster.
  useEffect(() => {
    loadLandmarker().catch(() => undefined);
  }, []);

  async function upload(front: Blob, turn: Blob) {
    setState("uploading");
    const form = new FormData();
    form.append("selfie_front", front, "front.jpg");
    form.append("selfie_turn", turn, "turn.jpg");
    form.append("liveness", "passed");
    try {
      const result = await call<S["MatchOut"]>(
        fetch(`/api/v1/guest/${code}/match`, {
          method: "POST",
          body: form,
          credentials: "same-origin",
          signal: AbortSignal.timeout(MATCH_TIMEOUT_MS),
        }).then(async (response) => {
          const body: unknown = await response.json().catch(() => undefined);
          return response.ok ? { response, data: body as S["MatchOut"] } : { response, error: body };
        }),
      );
      onDone(result.found);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : uploadProblem(e));
      setState("error");
    }
  }

  async function start() {
    setError(null);
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      setError(cameraProblem(null));
      setState("error");
      return;
    }
    setState("loading");
    setCheck(START);
    try {
      const [model, media] = await Promise.all([
        loadLandmarker(),
        navigator.mediaDevices.getUserMedia({
          video: { facingMode: "user", width: { ideal: 1280 } },
          audio: false,
        }),
      ]);
      stream.current = media;
      const el = video.current!;
      el.srcObject = media;
      await el.play();
      setState("running");
      let current = START;
      let front: Blob | null = null;
      const started = performance.now();
      const loop = async () => {
        if (!stream.current) return;
        if (performance.now() - started > 45_000) {
          stop();
          setError("That took too long. Find good light and try again.");
          setState("error");
          return;
        }
        const reading = readFrame(model, el, performance.now());
        const next = advance(current, reading);
        current = next.state;
        setCheck(current);
        if (next.action === "capture_front") front = await snapshot(el);
        if (next.action === "capture_turn" && front) {
          const turn = await snapshot(el);
          stop();
          void upload(front, turn);
          return;
        }
        frame.current = requestAnimationFrame(() => void loop());
      };
      frame.current = requestAnimationFrame(() => void loop());
    } catch (e) {
      stop();
      setError(cameraProblem(e));
      setState("error");
    }
  }

  return (
    <section aria-labelledby="selfie-title" className="mx-auto max-w-sm space-y-4">
      <div className="space-y-1">
        <h1 id="selfie-title" className="text-title font-semibold">
          Take your selfie
        </h1>
        {state === "idle" ? (
          <ol className="list-decimal space-y-1 pl-5 text-sm text-[var(--g-soft)]">
            <li>Find good light and hold your phone at eye level.</li>
            <li>Fit your face inside the oval.</li>
            <li>Blink, then turn your head slightly when asked.</li>
          </ol>
        ) : null}
      </div>
      <div className="relative aspect-[3/4] w-full overflow-hidden rounded-lg bg-black">
        <video
          ref={video}
          playsInline
          muted
          className={cn("size-full -scale-x-100 object-cover", state !== "running" && "opacity-40")}
        />
        <div
          aria-hidden
          className="pointer-events-none absolute inset-[12%] rounded-[50%] border-4 border-white/70"
        />
        {state !== "running" ? (
          <div className="absolute inset-0 flex items-center justify-center p-6 text-center text-white">
            {state === "loading" ? (
              "Starting the camera…"
            ) : state === "uploading" ? (
              "Finding your photos…"
            ) : (
              <Camera className="size-12" aria-hidden />
            )}
          </div>
        ) : null}
      </div>
      <p aria-live="polite" className="text-center text-lg font-medium">
        {state === "running"
          ? PROMPT[check.step]
          : state === "uploading"
            ? PROMPT.done
            : "We'll ask you to blink and turn your head slightly."}
      </p>
      {error ? (
        <p role="alert" className="text-danger text-center text-sm">
          {error}
        </p>
      ) : null}
      {state === "idle" || state === "error" ? (
        <Button className="h-12 w-full text-base" onClick={start}>
          <Camera className="size-5" aria-hidden />
          {state === "error" ? "Try again" : "Start camera"}
        </Button>
      ) : null}
      {onCancel && state !== "uploading" ? (
        <Button
          variant="ghost"
          className="h-12 w-full text-base"
          onClick={() => {
            stop();
            onCancel();
          }}
        >
          Back to my photos
        </Button>
      ) : null}
      <p className="text-caption text-center text-[var(--g-soft)]">
        Your selfies are deleted as soon as the search finishes.
      </p>
    </section>
  );
}

function PhotoGrid({
  photos,
  onOpen,
  children,
  wide = false,
}: {
  photos: Photo[];
  onOpen: (p: Photo) => void;
  children?: (p: Photo) => React.ReactNode;
  /** Two columns on phones, for tiles that carry their own buttons. */
  wide?: boolean;
}) {
  return (
    <ul className={cn("grid gap-1 sm:grid-cols-4", wide ? "grid-cols-2 gap-y-3" : "grid-cols-3")}>
      {photos.map((p) => (
        <li key={p.id} className="relative">
          <button
            type="button"
            className="block aspect-square w-full overflow-hidden bg-[var(--g-tint)]"
            onClick={() => onOpen(p)}
            aria-label="Open photo"
          >
            {/* eslint-disable-next-line @next/next/no-img-element -- signed thumbnail */}
            <img
              decoding="async"
              src={p.thumb_url ?? ""}
              alt=""
              loading="lazy"
              className="size-full object-cover"
            />
          </button>
          {children?.(p)}
        </li>
      ))}
    </ul>
  );
}

function Results({ code, event, onRetake }: { code: string; event: Event; onRetake: () => void }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState<Photo | null>(null);
  const [forgetting, setForgetting] = useState(false);
  const [searching, setSearching] = useState(false);
  const [saving, setSaving] = useState<{ done: number; total: number } | null>(null);
  /** What the guest wanted when we asked them to sign in; it runs once they have. */
  const [pending, setPending] = useState<"whatsapp" | "save" | null>(null);
  const prompt = useInstagramPrompt(event.instagram_url);
  const photos = useQuery(photosQuery(code));

  async function decide(photo: Photo, mine: boolean) {
    try {
      await call(
        api.POST("/api/v1/guest/{guest_code}/confirm", {
          params: { path: { guest_code: code } },
          body: mine ? { confirmed: [photo.id], rejected: [] } : { confirmed: [], rejected: [photo.id] },
        }),
      );
      await qc.invalidateQueries({ queryKey: ["guest", code, "photos"] });
      if (mine) toast.success("Thanks. We'll look for more photos of you.");
    } catch (e) {
      toast.error(message(e, "Couldn't save that."));
    }
  }
  /** Searches the event again with the photos already found of the guest; new finds land in "Maybe you". */
  async function findMore() {
    setSearching(true);
    try {
      const { added } = await call(
        api.POST("/api/v1/guest/{guest_code}/find-more", { params: { path: { guest_code: code } } }),
      );
      await qc.invalidateQueries({ queryKey: ["guest", code, "photos"] });
      if (added)
        toast.success(`Found ${added} more ${added === 1 ? "photo" : "photos"}. Check "Maybe you" below.`);
      else toast("No more photos of you found.");
    } catch (e) {
      toast.error(message(e, "Couldn't search for more photos."));
    } finally {
      setSearching(false);
    }
  }
  async function sendWhatsApp() {
    if (!event.signed_in) {
      setPending("whatsapp");
      return;
    }
    try {
      await call(api.POST("/api/v1/guest/{guest_code}/whatsapp", { params: { path: { guest_code: code } } }));
      toast.success("Sent. Check WhatsApp for your link.");
    } catch (e) {
      toast.error(message(e, "Couldn't send on WhatsApp."));
    }
  }
  async function forget() {
    if (!window.confirm("Delete your name, number and photo matches for this event? This can't be undone."))
      return;
    setForgetting(true);
    try {
      await call(api.POST("/api/v1/guest/{guest_code}/forget", { params: { path: { guest_code: code } } }));
      qc.removeQueries({ queryKey: ["guest", code, "photos"] });
      await qc.refetchQueries({ queryKey: ["guest", code], exact: true });
      toast.success("Done. We've deleted your details for this event.");
    } catch (e) {
      toast.error(message(e, "Couldn't delete your details."));
    } finally {
      setForgetting(false);
    }
  }

  const yours = photos.data?.yours ?? [];
  const maybe = photos.data?.maybe ?? [];
  const downloadable = yours.flatMap((p) => (p.download_url ? [p.download_url] : []));

  async function downloadAll() {
    if (!event.signed_in) {
      setPending("save");
      return;
    }
    setSaving({ done: 0, total: downloadable.length });
    try {
      await saveAll(downloadable, event.title, (done, total) => setSaving({ done, total }));
      toast.success(
        downloadable.length > PART_SIZE
          ? "Saved. Your photos are in a few ZIP files in your downloads."
          : "Saved. Your photos are in a ZIP file in your downloads.",
      );
      prompt();
    } catch {
      toast.error("Couldn't save all your photos. Check your connection and try again.");
    } finally {
      setSaving(null);
    }
  }
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-1">
          <h1 className="text-title font-semibold text-balance">
            {event.name ? `${event.name}, here` : "Here"} are your photos
          </h1>
          <p className="text-[var(--g-soft)]">{event.title}</p>
        </div>
        <Button variant="outline" className={TAP} onClick={onRetake}>
          <RefreshCw className="size-4" aria-hidden />
          Retake selfie
        </Button>
      </div>
      {photos.isPending ? <p className="text-sm text-[var(--g-soft)]">Loading your photos…</p> : null}
      {photos.isError ? (
        <p role="alert" className="text-danger text-sm">
          {message(photos.error, "Couldn't load your photos.")}
        </p>
      ) : null}
      {photos.isSuccess && !yours.length && !maybe.length ? (
        <div className="rounded-lg border border-dashed border-[var(--g-line)] bg-[var(--g-surface)] px-5 py-10 text-center">
          <p className="font-medium text-[var(--g-ink)]">No photos of you yet</p>
          <p className="mx-auto mt-1 max-w-sm text-sm text-[var(--g-soft)]">
            We didn&apos;t find you yet. The studio may still be uploading. Try again later, or retake your
            selfie in better light.
          </p>
        </div>
      ) : null}
      {yours.length ? (
        <section aria-labelledby="yours" className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id="yours" className="text-section font-semibold">
              Your photos <span className="text-[var(--g-soft)] tabular-nums">{yours.length}</span>
            </h2>
            {downloadable.length > 1 ? (
              <Button variant="outline" className={TAP} disabled={saving !== null} onClick={downloadAll}>
                <Download className="size-4" aria-hidden />
                {saving ? `Saving ${saving.done} of ${saving.total}` : "Download all"}
              </Button>
            ) : null}
          </div>
          <p className="sr-only" aria-live="polite">
            {saving ? `Saving photo ${saving.done} of ${saving.total}` : ""}
          </p>
          <PhotoGrid photos={yours} onOpen={setOpen} />
          <div className="flex flex-col gap-3 rounded-lg border border-[var(--g-line)] bg-[var(--g-surface)] p-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-[var(--g-soft)]">
              Missing some? We can look again using the photos we&apos;ve found of you. That helps with
              side-on and veiled shots.
            </p>
            <Button variant="outline" className={cn(TAP, "shrink-0")} disabled={searching} onClick={findMore}>
              <ScanSearch className="size-4" aria-hidden />
              {searching ? "Searching…" : "Find more of my photos"}
            </Button>
          </div>
        </section>
      ) : null}
      {maybe.length ? (
        <section aria-labelledby="maybe" className="space-y-3">
          <div className="space-y-1">
            <h2 id="maybe" className="text-section font-semibold">
              Maybe you <span className="text-[var(--g-soft)] tabular-nums">{maybe.length}</span>
            </h2>
            <p className="text-sm text-[var(--g-soft)]">
              Tell us which ones are you. We use them to find more of your photos.
            </p>
          </div>
          <PhotoGrid photos={maybe} onOpen={setOpen} wide>
            {(p) => (
              <div className="mt-1 grid grid-cols-2 gap-1">
                <Button
                  variant="outline"
                  className="h-11 px-2"
                  aria-label="This is me"
                  onClick={() => decide(p, true)}
                >
                  <Check className="size-4" aria-hidden /> Me
                </Button>
                <Button
                  variant="ghost"
                  className="h-11 px-2"
                  aria-label="Not me"
                  onClick={() => decide(p, false)}
                >
                  <X className="size-4" aria-hidden /> Not me
                </Button>
              </div>
            )}
          </PhotoGrid>
        </section>
      ) : null}
      {photos.isSuccess ? (
        <section
          aria-labelledby="studio-enquiry"
          className="flex flex-col gap-4 rounded-2xl border border-[var(--g-line)] bg-[var(--g-surface)] p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6"
        >
          <div className="space-y-1">
            <h2 id="studio-enquiry" className="text-section font-semibold text-balance">
              Planning a wedding or an event?
            </h2>
            <p className="max-w-md text-sm text-[var(--g-soft)]">
              {event.studio_name} took these photos. Tell them your date and they&apos;ll get back to you.
            </p>
          </div>
          <EnquireButton
            studioName={event.studio_name}
            className="shrink-0"
            post={(body) =>
              call(
                api.POST("/api/v1/guest/{guest_code}/enquire", {
                  params: { path: { guest_code: code } },
                  body: body as S["EnquiryIn"],
                }),
              )
            }
          />
        </section>
      ) : null}
      {yours.length && event.instagram_step ? (
        <FollowCard
          studioName={event.studio_name}
          handle={event.instagram_step.handle}
          url={event.instagram_step.url}
          facebookUrl={event.instagram_step.facebook_url}
        />
      ) : null}
      {yours.length ? <ReviewCard url={event.review_url} studioName={event.studio_name} /> : null}
      <footer className="flex flex-wrap items-center justify-end gap-3 border-t border-[var(--g-line)] pt-6">
        <Button variant="ghost" className={cn(TAP, "text-danger")} disabled={forgetting} onClick={forget}>
          Forget me
        </Button>
      </footer>
      {yours.length && event.whatsapp_enabled ? (
        <div className="fixed inset-x-0 bottom-0 z-40 border-t border-[var(--g-line)] bg-[var(--g-surface)] pb-[env(safe-area-inset-bottom)]">
          <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <p className="text-sm text-[var(--g-soft)]">
              <span className="font-display text-xl text-[var(--g-ink)] tabular-nums">{yours.length}</span>{" "}
              photos of you
            </p>
            <Button className="h-12 px-5 text-base" onClick={sendWhatsApp}>
              <MessageCircle className="size-5" aria-hidden />
              Send to my WhatsApp
            </Button>
          </div>
        </div>
      ) : null}
      <Dialog open={pending !== null} onOpenChange={(o) => !o && setPending(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {pending === "whatsapp" ? "Where should we send your photos?" : "Sign in to save them all"}
            </DialogTitle>
            <DialogDescription>
              One quick step. Your photos stay found; nothing to search again.
            </DialogDescription>
          </DialogHeader>
          <SignInForm
            code={code}
            event={event}
            onDone={() => {
              const next = pending;
              setPending(null);
              toast.success(
                next === "whatsapp" ? "Signed in. Tap Send to my WhatsApp." : "Signed in. Tap Download all.",
              );
            }}
          />
        </DialogContent>
      </Dialog>
      {open ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Photo"
          className="fixed inset-0 z-50 flex flex-col bg-black/95"
        >
          <div className="flex justify-end p-1">
            {open.download_url ? (
              <a
                href={open.download_url}
                onClick={prompt}
                className={cn(
                  buttonVariants({ variant: "ghost", size: "icon" }),
                  "size-11 text-white hover:bg-white/10 hover:text-white",
                )}
                aria-label="Download"
              >
                <Download className="size-5" aria-hidden />
              </a>
            ) : null}
            <Button
              size="icon"
              variant="ghost"
              className="size-11 text-white hover:bg-white/10 hover:text-white"
              aria-label="Close"
              onClick={() => setOpen(null)}
            >
              <X className="size-5" aria-hidden />
            </Button>
          </div>
          <div className="flex flex-1 items-center justify-center p-2">
            {/* eslint-disable-next-line @next/next/no-img-element -- signed display copy */}
            <img
              decoding="async"
              src={open.display_url ?? ""}
              srcSet={open.screen_url ? `${open.screen_url} 1280w, ${open.display_url} 2048w` : undefined}
              sizes="100vw"
              alt=""
              className="max-h-full max-w-full object-contain"
            />
          </div>
        </div>
      ) : null}
    </div>
  );
}

function SearchReadyEmail({ code, requested }: { code: string; requested: boolean }) {
  const qc = useQueryClient();
  const [email, setEmail] = useState("");
  const save = useMutation({
    mutationFn: () =>
      call(
        api.POST("/api/v1/guest/{guest_code}/ready-email", {
          params: { path: { guest_code: code } },
          body: { email },
        }),
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["guest", code] }),
  });
  return (
    <div className="mb-5 rounded-lg border border-[var(--g-line)] p-4 text-sm">
      <p>
        More photos are being prepared for face search. You can search now or come back when the batch is
        ready.
      </p>
      {requested || save.isSuccess ? (
        <p className="mt-2" role="status">
          We’ll email you when the photos are ready to search.
        </p>
      ) : (
        <form
          className="mt-3 flex flex-wrap items-end gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate(undefined, {
              onError: (error) => toast.error(message(error, "Couldn't save your email.")),
            });
          }}
        >
          <label className="min-w-0 flex-1">
            <span className="mb-1 block">Your email</span>
            <Input
              type="email"
              autoComplete="email"
              maxLength={254}
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? "Saving…" : "Email me when ready"}
          </Button>
        </form>
      )}
    </div>
  );
}

export function GuestApp({ code }: { code: string }) {
  const qc = useQueryClient();
  const [retake, setRetake] = useState(false);
  const event = useQuery({
    queryKey: ["guest", code],
    queryFn: () => call(api.GET("/api/v1/guest/{guest_code}", { params: { path: { guest_code: code } } })),
    retry: false,
  });
  if (event.isPending)
    return (
      <Shell>
        <p aria-busy="true" className="text-sm text-[var(--g-soft)]">
          Opening…
        </p>
      </Shell>
    );
  if (event.isError)
    return (
      <Shell>
        <div role="alert" className="space-y-4">
          <p className="text-[var(--g-ink)]">{message(event.error, "This event link isn't valid.")}</p>
          <Link href="/guest" className={cn(buttonVariants({ variant: "outline" }), THEMED_OUTLINE, TAP)}>
            Enter the event code
          </Link>
        </div>
      </Shell>
    );
  const e = event.data;
  const detailsStep = e.details ? 1 : 0;
  let body: React.ReactNode;
  let step: number;
  if (!e.consented) {
    step = 0;
    body = <Consent code={code} event={e} />;
  } else if (e.details && !e.details_done) {
    step = 1;
    // remounts once the number is confirmed, so the name given with the code fills in
    body = <DetailsForm key={String(e.phone_verified)} code={code} event={e} />;
  } else if (!e.matched || retake) {
    step = 1 + detailsStep;
    body = (
      <SelfieCheck
        code={code}
        onCancel={retake ? () => setRetake(false) : undefined}
        onDone={async (found) => {
          toast.success(foundMessage(found));
          // The results page needs both: fetch them together rather than one after the other.
          await Promise.all([
            qc.invalidateQueries({ queryKey: ["guest", code], exact: true }),
            qc.fetchQuery({ ...photosQuery(code), staleTime: 0 }),
          ]).catch(() => undefined);
          setRetake(false);
        }}
      />
    );
  } else {
    step = 2 + detailsStep;
    body = <Results code={code} event={e} onRetake={() => setRetake(true)} />;
  }
  return (
    <RegionProvider country={e.studio_country}>
      <Shell event={e} step={step}>
        {e.consented && e.indexing_pending ? (
          <SearchReadyEmail code={code} requested={e.ready_email_requested} />
        ) : null}
        {body}
      </Shell>
    </RegionProvider>
  );
}
