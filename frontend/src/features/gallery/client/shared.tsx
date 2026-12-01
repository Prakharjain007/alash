"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { LockKeyhole, Star } from "lucide-react";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { DatePicker } from "@/components/shared/date-picker";
import { SocialIcon } from "@/components/shared/social-icon";
import { FieldError } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { ApiError } from "@/lib/api/errors";
import { cn } from "@/lib/utils";
import { PhoneInput } from "@/components/shared/phone-input";
import { optionalMobile } from "@/lib/phone";

type Palette = {
  bg: string; // page
  surface: string; // cards, panels, the selection bar
  ink: string; // text
  soft: string; // secondary text (4.5:1 on bg and tint)
  accent: string; // buttons, active folder, progress, the decorative waves
  accentText: string; // the small label above titles (4.5:1 on bg and surface)
  onAccent: string; // text on accent (4.5:1)
  tint: string; // soft accent wash: chips, notes, photo placeholders
  line: string; // borders
};

/**
 * Gallery themes: the studio picks one per event and it colours the client gallery and the guest
 * selfie pages. These are studio-chosen content, the one place palettes outside the app's design
 * system appear (docs/design/DESIGN_SYSTEM.md). Every text pair is at least 4.5:1.
 */
const PALETTES: Record<string, Palette> = {
  classic: {
    bg: "#ffffff",
    surface: "#f5f6fa",
    ink: "#1b2340",
    soft: "#545c75",
    accent: "#1b2340",
    accentText: "#1b2340",
    onAccent: "#ffffff",
    tint: "#eceef6",
    line: "#dfe2ec",
  },
  marigold: {
    bg: "#fff8e8",
    surface: "#ffffff",
    ink: "#3b2a05",
    soft: "#6e5826",
    accent: "#c2410c",
    accentText: "#c2410c",
    onAccent: "#ffffff",
    tint: "#fde9bf",
    line: "#f1d9a6",
  },
  night: {
    bg: "#11152a",
    surface: "#1a2040",
    ink: "#f2f3f7",
    soft: "#a8afc5",
    accent: "#e3a008",
    accentText: "#e3a008",
    onAccent: "#1b1300",
    tint: "#232a4d",
    line: "#2f3762",
  },
  pastel: {
    bg: "#f7f2f8",
    surface: "#ffffff",
    ink: "#3a2a45",
    soft: "#6f5c7d",
    accent: "#9c3f77",
    accentText: "#9c3f77",
    onAccent: "#ffffff",
    tint: "#efe1f0",
    line: "#e2d0e5",
  },
  editorial: {
    bg: "#f3f3f1",
    surface: "#ffffff",
    ink: "#111111",
    soft: "#555555",
    accent: "#111111",
    accentText: "#111111",
    onAccent: "#ffffff",
    tint: "#e6e6e1",
    line: "#d8d8d2",
  },
  film: {
    bg: "#1b2340",
    surface: "#232c50",
    ink: "#f5f6f8",
    soft: "#b7bdd0",
    accent: "#e3a008",
    accentText: "#e3a008",
    onAccent: "#1b1300",
    tint: "#2a3459",
    line: "#36416c",
  },
  haldi: {
    bg: "#fffbea",
    surface: "#ffffff",
    ink: "#3d2e00",
    soft: "#6b5a1e",
    accent: "#f2b705",
    accentText: "#7a5a00",
    onAccent: "#3d2e00",
    tint: "#fff0b3",
    line: "#f3dd86",
  },
  mehendi: {
    bg: "#f4f8ef",
    surface: "#ffffff",
    ink: "#1f3318",
    soft: "#4e6346",
    accent: "#3a7320",
    accentText: "#3a7320",
    onAccent: "#ffffff",
    tint: "#e0edd3",
    line: "#cadfb8",
  },
  rani: {
    bg: "#fff4f8",
    surface: "#ffffff",
    ink: "#4a0e2c",
    soft: "#7d4a63",
    accent: "#c2185b",
    accentText: "#c2185b",
    onAccent: "#ffffff",
    tint: "#fde0ec",
    line: "#f5c6da",
  },
  peacock: {
    bg: "#f0f8f8",
    surface: "#ffffff",
    ink: "#0c2f3a",
    soft: "#46636b",
    accent: "#0f6e7a",
    accentText: "#0f6e7a",
    onAccent: "#ffffff",
    tint: "#d6edef",
    line: "#bcdfe2",
  },
  royal: {
    bg: "#2a0e14",
    surface: "#3a1520",
    ink: "#fbeee6",
    soft: "#d9b8b0",
    accent: "#d4a24c",
    accentText: "#d4a24c",
    onAccent: "#2a0e14",
    tint: "#47202b",
    line: "#5c2a37",
  },
};

const toVars = (p: Palette) =>
  ({
    "--g-bg": p.bg,
    "--g-surface": p.surface,
    "--g-ink": p.ink,
    "--g-soft": p.soft,
    "--g-accent": p.accent,
    "--g-accent-text": p.accentText,
    "--g-on-accent": p.onAccent,
    "--g-tint": p.tint,
    "--g-line": p.line,
  }) as React.CSSProperties;

export const THEME_STYLE: Record<string, React.CSSProperties> = Object.fromEntries(
  Object.entries(PALETTES).map(([name, p]) => [name, toVars(p)]),
);

/** The CSS variables for a theme name, falling back to Classic for unknown names. */
export function themeStyle(name: string | null | undefined): React.CSSProperties {
  return THEME_STYLE[name ?? ""] ?? THEME_STYLE.classic;
}

/** Swatch colours for the studio's theme picker. */
export function themeSwatch(name: string): [string, string, string] {
  const p = PALETTES[name] ?? PALETTES.classic;
  return [p.bg, p.accent, p.tint];
}

/** The main action on a themed page. */
export const ACCENT_BUTTON =
  "bg-[var(--g-accent)] text-[var(--g-on-accent)] hover:bg-[var(--g-accent)]/90 focus-visible:ring-[var(--g-accent)]/40";

/**
 * The soft backdrop of the client pages: two glows of the theme's accent in opposite corners and a
 * few flowing lines, like silk. Purely decorative, fixed behind the content, and a small inline SVG
 * so it stays light on low-end phones.
 */
export function ClientBackdrop({ contained = false }: { contained?: boolean }) {
  return (
    <div
      aria-hidden
      className={cn(
        "pointer-events-none inset-0 -z-10 overflow-hidden",
        // contained: fills its nearest positioned parent (the printed poster) instead of the screen
        contained ? "absolute" : "fixed",
      )}
      style={{
        background: [
          "radial-gradient(60rem 40rem at 0% 0%, color-mix(in srgb, var(--g-accent) 16%, transparent), transparent 60%)",
          "radial-gradient(50rem 36rem at 100% 100%, color-mix(in srgb, var(--g-accent) 14%, transparent), transparent 60%)",
          "var(--g-bg)",
        ].join(", "),
      }}
    >
      <svg
        className="absolute -top-10 -left-24 h-[26rem] w-[36rem] text-[var(--g-accent)] sm:-left-10"
        viewBox="0 0 560 400"
        fill="none"
      >
        <path d="M0 260C120 180 170 60 330 40C420 28 500 60 560 20V0H0Z" fill="currentColor" opacity="0.12" />
        {[0, 14, 28, 42].map((d) => (
          <path
            key={d}
            d={`M-20 ${300 - d}C110 ${220 - d} 170 ${90 - d} 320 ${70 - d}S520 ${90 - d} 580 ${40 - d}`}
            stroke="currentColor"
            strokeWidth="1"
            opacity={Number((0.34 - d / 200).toFixed(2))}
          />
        ))}
      </svg>
      <svg
        className="absolute -right-24 -bottom-16 h-[24rem] w-[34rem] text-[var(--g-accent)] sm:-right-10"
        viewBox="0 0 540 380"
        fill="none"
      >
        <path
          d="M540 120C430 150 380 300 210 330C130 344 60 330 0 380H540Z"
          fill="currentColor"
          opacity="0.12"
        />
        {[0, 14, 28].map((d) => (
          <path
            key={d}
            d={`M560 ${110 + d}C440 ${150 + d} 380 ${290 + d} 220 ${318 + d}S40 ${330 + d} -20 ${380 + d}`}
            stroke="currentColor"
            strokeWidth="1"
            opacity={Number((0.34 - d / 200).toFixed(2))}
          />
        ))}
      </svg>
    </div>
  );
}

/** A frosted card floating on the backdrop (sign-in, titles, the guest welcome). */
export const CLIENT_CARD =
  "rounded-2xl border border-[var(--g-line)]/80 bg-[var(--g-surface)]/85 shadow-[0_24px_60px_-32px_rgb(0_0_0/0.4)] backdrop-blur-md";

/** The small spaced label above a client page's title, e.g. "Your gallery". */
export function ClientLabel({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <p
      className={cn(
        "text-[0.6875rem] font-semibold tracking-[0.28em] text-[var(--g-accent-text)] uppercase",
        className,
      )}
    >
      {children}
    </p>
  );
}

/** "Photos are private", under the sign-in card. */
export function PrivateNote({ children = "Photos are private" }: { children?: React.ReactNode }) {
  return (
    <p className="flex items-center justify-center gap-1.5 text-xs text-[var(--g-soft)]">
      <LockKeyhole className="size-3.5" aria-hidden />
      {children}
    </p>
  );
}

/** Public pages: 44px minimum touch target for buttons and links. */
export const TAP = "h-11 px-4 text-sm";

/**
 * The studio's brand at the top of every public page: a thin band in the studio's brand colour,
 * then the logo (or the name when there is no logo). `actions` sit on the right.
 */
export function BrandBar({
  name,
  logoUrl,
  brandColor,
  actions,
  className,
}: {
  name: string;
  logoUrl: string | null | undefined;
  brandColor: string | null | undefined;
  actions?: React.ReactNode;
  className?: string;
}) {
  return (
    <>
      <div aria-hidden className="h-1 w-full" style={{ background: brandColor ?? "currentColor" }} />
      <div className={cn("flex min-h-16 items-center justify-between gap-3 py-3", className)}>
        {logoUrl ? (
          // eslint-disable-next-line @next/next/no-img-element -- signed logo URL
          <img
            decoding="async"
            src={logoUrl}
            alt={name}
            className="h-10 max-w-[55%] object-contain object-left"
          />
        ) : (
          <span className="text-subsection truncate font-semibold">{name}</span>
        )}
        {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
      </div>
    </>
  );
}

const schema = z
  .object({
    name: z.string().trim().min(1, "Enter your name").max(120),
    phone: optionalMobile,
    email: z.union([z.literal(""), z.email("Enter a valid email")]),
    event_date: z.string(),
    message: z.string().max(2000),
  })
  .refine((v) => v.phone || v.email, { message: "Add a mobile number or email", path: ["phone"] });

/** The Enquire button: sends a lead to the studio's CRM. */
export function EnquireButton({
  post,
  studioName,
  primary = false,
  className,
}: {
  post: (body: object) => Promise<unknown>;
  studioName: string;
  /** True where enquiring is the page's main action. */
  primary?: boolean;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", phone: "", email: "", event_date: "", message: "" },
  });
  const onSubmit = form.handleSubmit(async (v) => {
    try {
      await post({
        name: v.name,
        phone: v.phone || null,
        email: v.email || null,
        event_date: v.event_date || null,
        message: v.message || null,
      });
      toast.success(`Sent. ${studioName} will get back to you.`);
      setOpen(false);
      form.reset();
    } catch (e) {
      toast.error(
        e instanceof ApiError
          ? (Object.values(e.fieldErrors())[0] ?? e.message)
          : "Couldn't send. Try again.",
      );
    }
  });
  return (
    <>
      <Button
        variant={primary ? "default" : "outline"}
        className={cn(TAP, className)}
        onClick={() => setOpen(true)}
      >
        Enquire
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Ask {studioName} about your event</DialogTitle>
            <DialogDescription>They&apos;ll reply on the number or email you give.</DialogDescription>
          </DialogHeader>
          <form onSubmit={onSubmit} noValidate className="space-y-4">
            <div>
              <Label htmlFor="enq-name">Your name</Label>
              <Input id="enq-name" className="h-11" {...form.register("name")} />
              <FieldError message={form.formState.errors.name?.message} />
            </div>
            <div>
              <Label htmlFor="enq-phone">Mobile</Label>
              <PhoneInput id="enq-phone" {...form.register("phone")} />
              <FieldError message={form.formState.errors.phone?.message} />
            </div>
            <div>
              <Label htmlFor="enq-email">Email</Label>
              <Input id="enq-email" className="h-11" type="email" {...form.register("email")} />
              <FieldError message={form.formState.errors.email?.message} />
            </div>
            <div>
              <Label htmlFor="enq-date">Event date (if you know it)</Label>
              <Controller
                control={form.control}
                name="event_date"
                render={({ field }) => (
                  <DatePicker
                    id="enq-date"
                    size="lg"
                    value={field.value}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    fromDate={new Date()}
                  />
                )}
              />
            </div>
            <div>
              <Label htmlFor="enq-msg">Message</Label>
              <Textarea
                id="enq-msg"
                rows={3}
                placeholder="e.g. Indore, a wedding with 3 functions"
                {...form.register("message")}
              />
            </div>
            <Button type="submit" className={cn(TAP, "w-full")} disabled={form.formState.isSubmitting}>
              {form.formState.isSubmitting ? "Sending…" : "Send enquiry"}
            </Button>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}

/** After a download, invite the visitor to follow the studio (PRD L). */
export function useInstagramPrompt(url: string | null | undefined) {
  return () => {
    if (!url) return;
    toast("Enjoying the photos?", {
      action: { label: "Follow on Instagram", onClick: () => window.open(url, "_blank", "noopener") },
      duration: 8000,
    });
  };
}

/**
 * An optional, polite review card linking to the studio's Google review page (owner decision
 * 2026-11-26). Never a gate: photos and downloads work the same whether or not anyone reviews.
 * "Not now" hides it on this phone.
 */
export function ReviewCard({ url, studioName }: { url: string | null | undefined; studioName: string }) {
  const key = `review-card:${url ?? ""}`;
  const [hidden, setHidden] = useState(() => {
    try {
      return typeof window !== "undefined" && window.localStorage.getItem(key) === "hidden";
    } catch {
      return false;
    }
  });
  if (!url || hidden) return null;
  function dismiss() {
    setHidden(true);
    try {
      window.localStorage.setItem(key, "hidden");
    } catch {
      // private mode: hidden for this visit only
    }
  }
  return (
    <section
      aria-labelledby="review-card"
      className="flex flex-col gap-4 rounded-2xl border border-[var(--g-line)] bg-[var(--g-surface)] p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6"
    >
      <div className="space-y-1">
        <h2 id="review-card" className="text-section font-semibold text-balance">
          Enjoyed your photos?
        </h2>
        <p className="max-w-md text-sm text-[var(--g-soft)]">
          A short Google review helps {studioName} more than you&apos;d think.
        </p>
      </div>
      <div className="flex shrink-0 gap-2">
        <Button variant="ghost" className={TAP} onClick={dismiss}>
          Not now
        </Button>
        <a
          href={url}
          target="_blank"
          rel="noopener noreferrer"
          onClick={dismiss}
          className={cn(buttonVariants({ variant: "outline" }), TAP)}
        >
          <Star className="size-4" aria-hidden />
          Review on Google
        </a>
      </div>
    </section>
  );
}

/**
 * Whether this phone has already seen a studio's Instagram step. Shown once per guest device
 * (owner decision 2026-11-29); without storage (private mode) it shows once per visit.
 */
export function useFollowStep(handle: string | null | undefined) {
  const key = `follow-step:${handle ?? ""}`;
  const [doneNow, setDoneNow] = useState(false);
  let stored = false;
  try {
    stored = Boolean(handle) && typeof window !== "undefined" && window.localStorage.getItem(key) === "seen";
  } catch {
    // storage blocked: shown once per visit
  }
  function done() {
    setDoneNow(true);
    try {
      window.localStorage.setItem(key, "seen");
    } catch {
      // private mode: shown again next visit
    }
  }
  return { show: Boolean(handle) && !stored && !doneNow, done };
}

/**
 * "Follow us" card: Instagram and/or Facebook buttons beside the photos. Optional: it never blocks
 * anything, "Not now" hides it on this phone, and a follow can't be checked so we never say one happened.
 */
export function FollowCard({
  studioName,
  handle,
  url,
  facebookUrl,
}: {
  studioName: string;
  handle?: string | null;
  url?: string | null;
  facebookUrl?: string | null;
}) {
  const follow = useFollowStep(handle ?? facebookUrl);
  if (!follow.show || (!url && !facebookUrl)) return null;
  const outline = cn(
    buttonVariants({ variant: "outline" }),
    "h-11 border-[var(--g-line)] bg-transparent text-current hover:bg-[var(--g-tint)]",
  );
  return (
    <section
      aria-labelledby="follow-title"
      className={cn(CLIENT_CARD, "flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between")}
    >
      <div className="space-y-1">
        <h2 id="follow-title" className="font-display text-xl font-semibold">
          Follow {studioName}
        </h2>
        <p className="text-sm text-[var(--g-soft)]">
          New weddings and events, if you&apos;d like to see more.
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        {url ? (
          <a href={url} target="_blank" rel="noopener noreferrer" className={outline} onClick={follow.done}>
            <SocialIcon kind="instagram" className="size-4" />
            {handle ?? "Instagram"}
          </a>
        ) : null}
        {facebookUrl ? (
          <a
            href={facebookUrl}
            target="_blank"
            rel="noopener noreferrer"
            className={outline}
            onClick={follow.done}
          >
            <SocialIcon kind="facebook" className="size-4" />
            Facebook
          </a>
        ) : null}
        <Button variant="ghost" className="h-11 text-current" onClick={follow.done}>
          Not now
        </Button>
      </div>
    </section>
  );
}
