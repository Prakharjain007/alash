"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Camera, Check, Download, Images, MessageCircle, RefreshCw, ShieldCheck, X } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { PoweredBy } from "@/components/layout/brand";
import { StudioLinkIcons } from "@/components/shared/studio-links";
import { Button, buttonVariants } from "@/components/ui/button";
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
  CLIENT_CARD,
  ClientBackdrop,
  ClientLabel,
  EnquireButton,
  PrivateNote,
  TAP,
  themeStyle,
  useInstagramPrompt,
} from "../gallery/client/shared";
import { loadLandmarker, readFrame, snapshot } from "./liveness";
import { PART_SIZE, saveAll } from "./save-all";
import { advance, PROMPT, START, type CheckState } from "./liveness-steps";

type Event = S["GuestEvent"];
type Photo = S["GuestPhoto"];

const message = (e: unknown, fallback: string) => (e instanceof ApiError ? e.message : fallback);

const STEPS = ["Sign in", "Consent", "Selfie", "Your photos"] as const;

/** Outline-style links on the themed guest pages. */
const THEMED_OUTLINE = "border-[var(--g-line)] bg-transparent text-current hover:bg-[var(--g-tint)]";

/** Where the guest is in the flow: sign in → consent → selfie + blink → results. */
function Steps({ current }: { current: number }) {
  return (
    <nav aria-label="Progress" className="space-y-2">
      <p className="text-caption text-[var(--g-soft)]">
        Step {current + 1} of {STEPS.length}:{" "}
        <span className="font-medium text-[var(--g-ink)]">{STEPS[current]}</span>
      </p>
      <ol className="grid grid-cols-4 gap-1.5">
        {STEPS.map((label, i) => (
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
        "[&_[data-slot=button][data-variant=default]]:bg-[var(--g-accent)] [&_[data-slot=button][data-variant=default]]:text-[var(--g-on-accent)]",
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
        {step !== undefined ? <Steps current={step} /> : null}
        {children}
        <PrivateNote>Your selfie is deleted right after matching</PrivateNote>
        <PoweredBy className="text-[var(--g-soft)]" />
      </main>
    </div>
  );
}

function SignIn({ code, event }: { code: string; event: Event }) {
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
    } catch (err) {
      setError(message(err, "Couldn't check the code."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className={cn(CLIENT_CARD, "space-y-4 px-5 py-7 text-center sm:px-8")}>
        <ClientLabel>Find your photos</ClientLabel>
        <h1 className="text-title font-semibold text-balance">{event.title}</h1>
        <p className="mx-auto max-w-prose text-[var(--g-soft)]">
          Take a selfie and we&apos;ll show you every photo you&apos;re in. Sign in first so we can send them
          to you.
        </p>
        <ol className="grid gap-2 text-left sm:grid-cols-3">
          {[
            event.whatsapp_enabled
              ? { icon: MessageCircle, text: "Sign in with WhatsApp" }
              : { icon: ShieldCheck, text: "Sign in with Google" },
            { icon: Camera, text: "Take one selfie" },
            { icon: Images, text: "Get every photo you're in" },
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
      </section>
      {!event.whatsapp_enabled ? (
        // Until WhatsApp is set up, guests sign in with Google only.
        <div className={cn(CLIENT_CARD, "mx-auto max-w-md space-y-4 p-6")}>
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
        <form onSubmit={send} className={cn(CLIENT_CARD, "mx-auto max-w-md space-y-4 p-6")}>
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
        <form onSubmit={verify} className={cn(CLIENT_CARD, "mx-auto max-w-md space-y-4 p-6")}>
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
      <div className="flex items-start gap-3">
        <ShieldCheck className="text-success mt-1 size-8 shrink-0" aria-hidden />
        <h1 id="consent-title" className="text-title font-semibold text-balance">
          Before we look at your selfie
        </h1>
      </div>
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
            We keep the list of photos you&apos;re in, and your name and number, until the gallery expires.
            Then they are deleted.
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

function SelfieCheck({ code, onDone }: { code: string; onDone: (found: number) => void }) {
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

  async function upload(front: Blob, turn: Blob) {
    setState("uploading");
    const form = new FormData();
    form.append("selfie_front", front, "front.jpg");
    form.append("selfie_turn", turn, "turn.jpg");
    form.append("liveness", "passed");
    try {
      const result = await call<S["MatchOut"]>(
        fetch(`/api/v1/guest/${code}/match`, { method: "POST", body: form, credentials: "same-origin" }).then(
          async (response) => {
            const body: unknown = await response.json().catch(() => undefined);
            return response.ok ? { response, data: body as S["MatchOut"] } : { response, error: body };
          },
        ),
      );
      onDone(result.found);
    } catch (e) {
      setError(message(e, "Couldn't search the photos. Try again."));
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
  const [saving, setSaving] = useState<{ done: number; total: number } | null>(null);
  const prompt = useInstagramPrompt(event.instagram_url);
  const photos = useQuery({
    queryKey: ["guest", code, "photos"],
    queryFn: () =>
      call(api.GET("/api/v1/guest/{guest_code}/photos", { params: { path: { guest_code: code } } })),
  });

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
  async function sendWhatsApp() {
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
  let body: React.ReactNode;
  let step: number;
  if (!e.signed_in) {
    step = 0;
    body = <SignIn code={code} event={e} />;
  } else if (!e.consented) {
    step = 1;
    body = <Consent code={code} event={e} />;
  } else if (!e.matched || retake) {
    step = 2;
    body = (
      <SelfieCheck
        code={code}
        onDone={async (found) => {
          setRetake(false);
          toast.success(found ? `Found ${found} photos of you.` : "Search finished.");
          await qc.invalidateQueries({ queryKey: ["guest", code] });
        }}
      />
    );
  } else {
    step = 3;
    body = <Results code={code} event={e} onRetake={() => setRetake(true)} />;
  }
  return (
    <RegionProvider country={e.studio_country}>
      <Shell event={e} step={step}>
        {body}
      </Shell>
    </RegionProvider>
  );
}
