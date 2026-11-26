"use client";

import { Check, Heart, ScanFace, ShieldCheck, Star, RotateCcw, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";

import { EASE_OUT } from "@/components/marketing/motion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

import type { DemoKind } from "./content";
import { Tile } from "./drawn";

/**
 * Small hands-on demos with sample data. Nothing is sent anywhere; each one only shows how the
 * product reacts. Motion answers the visitor's click (150–300 ms) and honours reduced motion
 * through the marketing MotionRoot.
 */
export function FeatureDemo({ kind }: { kind: DemoKind }) {
  if (kind === "clash") return <ClashDemo />;
  if (kind === "gst") return <GstDemo />;
  if (kind === "selection") return <SelectionDemo />;
  return <FaceSearchDemo />;
}

const swap = {
  initial: { opacity: 0, y: 6 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: -4, transition: { duration: 0.12 } },
  transition: { duration: 0.24, ease: EASE_OUT },
};

function DemoCard({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={cn("bg-surface border-line shadow-card rounded-2xl border p-5 sm:p-7", className)}>
      {children}
    </div>
  );
}

/* ---------- Bookings: crew clash ---------- */

const CREW = [
  { id: "rohan", name: "Rohan", role: "Candid photographer", busy: "Mehta & Shah wedding" },
  { id: "meera", name: "Meera", role: "Cinematographer", busy: null },
  { id: "kabir", name: "Kabir", role: "Traditional photographer", busy: null },
] as const;

function ClashDemo() {
  const [picked, setPicked] = useState<string | null>(null);
  const person = CREW.find((c) => c.id === picked) ?? null;
  return (
    <DemoCard className="grid gap-8 md:grid-cols-2">
      <div>
        <p className="font-display text-2xl font-semibold">Wedding</p>
        <p className="text-ink-soft mt-1 text-sm">Saturday 12 December, Riverside lawns, Udaipur</p>
        <fieldset className="mt-6">
          <legend className="text-ink text-subsection font-semibold">Assign a photographer</legend>
          <div className="mt-3 space-y-2">
            {CREW.map((c) => (
              <label
                key={c.id}
                className={cn(
                  "border-line hover:bg-surface-sunken flex min-h-11 cursor-pointer items-center gap-3 rounded-lg border px-3 py-2 text-sm transition-colors",
                  picked === c.id && "border-burgundy bg-champagne-subtle",
                )}
              >
                <input
                  type="radio"
                  name="crew"
                  value={c.id}
                  checked={picked === c.id}
                  onChange={() => setPicked(c.id)}
                  className="accent-oxblood size-4"
                />
                <span className="flex-1">
                  <span className="text-ink block font-medium">{c.name}</span>
                  <span className="text-ink-muted text-caption">{c.role}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>
      </div>
      <div
        aria-live="polite"
        className="bg-paper border-line flex min-h-48 flex-col justify-center rounded-xl border p-5"
      >
        <AnimatePresence mode="wait" initial={false}>
          {!person ? (
            <motion.p key="none" {...swap} className="text-ink-muted text-sm">
              Pick someone to see the check run.
            </motion.p>
          ) : person.busy ? (
            <motion.div key={person.id} {...swap}>
              <Badge variant="warning">Crew clash</Badge>
              <p className="text-ink mt-3 text-sm font-medium">
                {person.name} is already on the {person.busy} that day.
              </p>
              <p className="text-ink-soft mt-2 text-sm leading-6">
                You can still save: the warning never blocks you. Most studios pick someone else here.
              </p>
            </motion.div>
          ) : (
            <motion.div key={person.id} {...swap}>
              <Badge variant="success">No clashes</Badge>
              <p className="text-ink mt-3 text-sm font-medium">{person.name} is free on 12 December.</p>
              <p className="text-ink-soft mt-2 text-sm leading-6">
                Saved to the function. Send them the venue and the family&apos;s contact people on WhatsApp.
              </p>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </DemoCard>
  );
}

/* ---------- Billing: GST presets ---------- */

const PACKAGE_PAISE = 2_50_000_00; // ₹2,50,000 sample package
const RATES = [18, 12, 5] as const;
type Mode = "exclusive" | "inclusive" | "none";

/** Integer-paise GST, the way an invoice computes it. */
export function gstBreakdown(amountPaise: number, rate: number, mode: Mode) {
  if (mode === "none") return { taxable: amountPaise, gst: 0, total: amountPaise };
  if (mode === "exclusive") {
    const gst = Math.round((amountPaise * rate) / 100);
    return { taxable: amountPaise, gst, total: amountPaise + gst };
  }
  const taxable = Math.round((amountPaise * 100) / (100 + rate));
  return { taxable, gst: amountPaise - taxable, total: amountPaise };
}

function GstDemo() {
  const [rate, setRate] = useState<(typeof RATES)[number]>(18);
  const [mode, setMode] = useState<Mode>("exclusive");
  const b = gstBreakdown(PACKAGE_PAISE, rate, mode);
  const rows = [
    { label: "Taxable value", value: b.taxable },
    { label: mode === "none" ? "GST (not charged)" : `GST at ${rate}%`, value: b.gst },
  ];
  return (
    <DemoCard className="grid gap-8 md:grid-cols-2">
      <div className="space-y-6">
        <div>
          <p className="font-display text-2xl font-semibold">Gold wedding package</p>
          <p className="text-ink-soft mt-1 text-sm">
            Quoted at <span className="tabular-nums">{formatPaise(PACKAGE_PAISE)}</span>
          </p>
        </div>
        <fieldset>
          <legend className="text-ink text-subsection font-semibold">GST rate</legend>
          <div className="mt-3 flex flex-wrap gap-2">
            {RATES.map((r) => (
              <Button
                key={r}
                type="button"
                variant={rate === r ? "default" : "outline"}
                size="lg"
                aria-pressed={rate === r}
                disabled={mode === "none"}
                onClick={() => setRate(r)}
              >
                {r}%
              </Button>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend className="text-ink text-subsection font-semibold">The quoted price</legend>
          <div className="mt-3 space-y-2">
            {(
              [
                ["exclusive", "Excludes GST, add it on top"],
                ["inclusive", "Includes GST"],
                ["none", "No GST"],
              ] as const
            ).map(([value, label]) => (
              <label key={value} className="flex min-h-11 cursor-pointer items-center gap-3 text-sm">
                <input
                  type="radio"
                  name="gst-mode"
                  value={value}
                  checked={mode === value}
                  onChange={() => setMode(value)}
                  className="accent-oxblood size-4"
                />
                {label}
              </label>
            ))}
          </div>
        </fieldset>
      </div>
      <div className="bg-paper border-line rounded-xl border p-5" aria-live="polite">
        <p className="text-ink-soft text-sm">Invoice</p>
        <dl className="divide-line mt-3 divide-y text-sm">
          {rows.map((r) => (
            <div key={r.label} className="flex items-center justify-between gap-4 py-3">
              <dt className="text-ink-soft min-w-0">{r.label}</dt>
              <dd className="text-ink shrink-0 tabular-nums">{formatPaise(r.value)}</dd>
            </div>
          ))}
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 pt-4">
            <dt className="text-ink font-medium">Total</dt>
            <dd className="font-display shrink-0 text-2xl font-semibold whitespace-nowrap tabular-nums sm:text-3xl">
              <AnimatePresence mode="wait" initial={false}>
                <motion.span key={b.total} {...swap} className="inline-block">
                  {formatPaise(b.total)}
                </motion.span>
              </AnimatePresence>
            </dd>
          </div>
        </dl>
        {mode !== "none" ? (
          <p className="text-ink-muted text-caption mt-4 tabular-nums">
            Within your state this splits into CGST and SGST at {rate / 2}% each.
          </p>
        ) : null}
      </div>
    </DemoCard>
  );
}

/* ---------- Delivery: selection with a pick limit ---------- */

type Mark = "selected" | "important" | "remove";
const LIMIT = 4;
const FRAMES = ["DSC 2041", "DSC 2044", "DSC 2050", "DSC 2057", "DSC 2063", "DSC 2071"];
const MARKS: { value: Mark; label: string; icon: typeof Heart }[] = [
  { value: "selected", label: "Selected", icon: Heart },
  { value: "important", label: "Important", icon: Star },
  { value: "remove", label: "Remove", icon: X },
];

function SelectionDemo() {
  const [marks, setMarks] = useState<Record<string, Mark | undefined>>({});
  const picks = Object.values(marks).filter((m) => m === "selected" || m === "important").length;
  const removed = Object.values(marks).filter((m) => m === "remove").length;
  const full = picks >= LIMIT;

  function toggle(frame: string, mark: Mark) {
    setMarks((m) => ({ ...m, [frame]: m[frame] === mark ? undefined : mark }));
  }

  return (
    <DemoCard>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div aria-live="polite">
          <p className="font-display text-3xl font-semibold tabular-nums">
            {picks} of {LIMIT} picks
          </p>
          <p className="text-ink-soft mt-1 text-sm">
            {full
              ? "Limit reached. Unmark a photo to pick another."
              : `${removed} marked to remove. Selected and Important both count as picks.`}
          </p>
        </div>
        <Button type="button" variant="outline" onClick={() => setMarks({})} disabled={!picks && !removed}>
          Clear picks
        </Button>
      </div>
      <ul className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3">
        {FRAMES.map((frame) => {
          const current = marks[frame];
          return (
            <li key={frame}>
              <motion.div
                animate={{
                  opacity: current === "remove" ? 0.45 : 1,
                  scale: current && current !== "remove" ? 0.97 : 1,
                }}
                transition={{ duration: 0.2, ease: EASE_OUT }}
              >
                <Tile
                  label={frame}
                  className={cn(
                    current === "selected" && "ring-oxblood ring-2",
                    current === "important" && "ring-champagne-deep ring-2",
                  )}
                />
              </motion.div>
              <div role="group" aria-label={`Mark ${frame}`} className="mt-2 grid grid-cols-3 gap-1">
                {MARKS.map(({ value, label, icon: Icon }) => {
                  const on = current === value;
                  const blocked =
                    !on && full && value !== "remove" && current !== "selected" && current !== "important";
                  return (
                    <button
                      key={value}
                      type="button"
                      aria-pressed={on}
                      aria-label={`${label}: ${frame}`}
                      disabled={blocked}
                      onClick={() => toggle(frame, value)}
                      className={cn(
                        "focus-visible:ring-burgundy grid h-11 place-items-center rounded-md border transition-colors focus-visible:ring-2 focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-40",
                        on
                          ? value === "remove"
                            ? "bg-surface-sunken border-line-strong text-ink"
                            : "bg-oxblood border-oxblood text-paper"
                          : "border-line text-ink-soft hover:bg-surface-sunken",
                      )}
                    >
                      <Icon aria-hidden className="size-4" />
                    </button>
                  );
                })}
              </div>
            </li>
          );
        })}
      </ul>
    </DemoCard>
  );
}

/* ---------- Face search: guest walkthrough ---------- */

const STEPS = ["Consent", "Selfie check", "Your photos", "Selfie deleted"] as const;

function FaceSearchDemo() {
  const [step, setStep] = useState(0);
  const [agreed, setAgreed] = useState(false);
  const [blinked, setBlinked] = useState(false);
  const canNext = (step === 0 && agreed) || (step === 1 && blinked) || step === 2;

  return (
    <DemoCard className="grid gap-8 md:grid-cols-[14rem_minmax(0,1fr)]">
      <ol className="space-y-1" aria-label="Steps">
        {STEPS.map((s, i) => (
          <li
            key={s}
            aria-current={i === step ? "step" : undefined}
            className={cn(
              "flex min-h-11 items-center gap-3 rounded-md px-3 text-sm",
              i === step ? "bg-champagne-subtle text-ink font-medium" : "text-ink-soft",
            )}
          >
            <span
              className={cn(
                "text-caption grid size-6 shrink-0 place-items-center rounded-full tabular-nums",
                i < step
                  ? "bg-success text-paper"
                  : i === step
                    ? "bg-oxblood text-paper"
                    : "bg-surface-sunken",
              )}
            >
              {i < step ? <Check aria-hidden className="size-3.5" /> : i + 1}
            </span>
            {s}
          </li>
        ))}
      </ol>

      <div className="bg-paper border-line flex min-h-72 flex-col rounded-xl border p-5" aria-live="polite">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={step} {...swap} className="flex-1">
            {step === 0 && (
              <div>
                <p className="font-display text-2xl font-semibold">Before we search</p>
                <p className="text-ink-soft mt-2 text-sm leading-6">
                  We compare your selfie with this wedding&apos;s photos only, then delete the selfie. You can
                  ask us to forget you at any time.
                </p>
                <label className="mt-5 flex min-h-11 cursor-pointer items-center gap-3 text-sm">
                  <input
                    type="checkbox"
                    checked={agreed}
                    onChange={(e) => setAgreed(e.target.checked)}
                    className="accent-oxblood size-4"
                  />
                  I agree to a one-time face search
                </label>
              </div>
            )}
            {step === 1 && (
              <div className="flex flex-col items-center text-center">
                <motion.span
                  animate={blinked ? { scale: [1, 0.94, 1] } : { scale: 1 }}
                  transition={{ duration: 0.3, ease: EASE_OUT }}
                  className={cn(
                    "grid size-28 place-items-center rounded-full border-2 border-dashed",
                    blinked ? "border-success" : "border-burgundy",
                  )}
                >
                  <ScanFace
                    aria-hidden
                    className={cn("size-10", blinked ? "text-success" : "text-burgundy")}
                  />
                </motion.span>
                <p className="text-ink-soft mt-4 text-sm">
                  {blinked
                    ? "Blink seen. Two selfies taken."
                    : "In the real flow the camera checks for a blink and a turn."}
                </p>
                <Button
                  type="button"
                  variant="outline"
                  className="mt-4"
                  onClick={() => setBlinked(true)}
                  disabled={blinked}
                >
                  Pretend to blink
                </Button>
              </div>
            )}
            {step === 2 && (
              <div>
                <p className="font-display text-2xl font-semibold">Photos you appear in</p>
                <p className="text-ink-soft mt-2 text-sm">Best matches first. Tap “This is me” to confirm.</p>
                <div className="mt-4 grid grid-cols-3 gap-2 sm:grid-cols-6">
                  {Array.from({ length: 6 }, (_, i) => (
                    <Tile key={i} />
                  ))}
                </div>
              </div>
            )}
            {step === 3 && (
              <div>
                <Badge variant="success">Selfie deleted</Badge>
                <p className="font-display mt-4 text-2xl font-semibold">Sent to your WhatsApp</p>
                <p className="text-ink-soft mt-2 text-sm leading-6">
                  The selfie was deleted the moment the search finished. The event&apos;s face data is deleted
                  when the studio&apos;s event expires.
                </p>
                <p className="text-ink-soft mt-4 flex items-center gap-2 text-sm">
                  <ShieldCheck aria-hidden className="text-success size-4" />
                  Nothing was stored from this demo.
                </p>
              </div>
            )}
          </motion.div>
        </AnimatePresence>
        <div className="mt-6 flex flex-wrap justify-end gap-2">
          {step === 3 ? (
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                setStep(0);
                setAgreed(false);
                setBlinked(false);
              }}
            >
              <RotateCcw aria-hidden />
              Start again
            </Button>
          ) : (
            <>
              {step > 0 ? (
                <Button type="button" variant="ghost" onClick={() => setStep((s) => s - 1)}>
                  Back
                </Button>
              ) : null}
              <Button
                type="button"
                variant="outline"
                disabled={!canNext}
                onClick={() => setStep((s) => s + 1)}
              >
                {step === 2 ? "Send to WhatsApp" : "Continue"}
              </Button>
            </>
          )}
        </div>
      </div>
    </DemoCard>
  );
}
