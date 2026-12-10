"use client";

import { useMutation } from "@tanstack/react-query";
import { CalendarDays, CheckCircle2, FileText, Images, MapPin, Phone, Star } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatPaise, paiseToRupeesInput, rupeesToPaise } from "@/lib/format";

import { PLAN_STATUS, planBadgeLabel } from "./payment-plan";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

type Tracking = S["WeddingTracking"];
type Info = S["ShareInfo"];

const CARD = "bg-surface border-line shadow-card space-y-4 rounded-2xl border p-5 sm:p-6";
const METHODS: { value: S["PaymentReportIn"]["method"]; label: string }[] = [
  { value: "upi", label: "UPI" },
  { value: "bank_transfer", label: "Bank transfer" },
  { value: "card", label: "Card" },
  { value: "cheque", label: "Cheque" },
  { value: "cash", label: "Cash" },
  { value: "other", label: "Other" },
];
const REPORT_STATUS = {
  pending: { label: "Waiting for the studio", variant: "warning" },
  approved: { label: "Confirmed", variant: "success" },
  declined: { label: "Not matched", variant: "danger" },
} as const;

function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** Whole days from today to an ISO date (negative once it has passed). */
function daysUntil(iso: string): number {
  const [y, m, d] = iso.split("-").map(Number);
  const [ty, tm, td] = todayIso().split("-").map(Number);
  return Math.round((Date.UTC(y, m - 1, d) - Date.UTC(ty, tm - 1, td)) / 86_400_000);
}

function countdown(iso: string | null): string | null {
  if (!iso) return null;
  const days = daysUntil(iso);
  if (days > 1) return `${days} days to go`;
  if (days === 1) return "Tomorrow";
  if (days === 0) return "Today";
  return null;
}

/** Shrinks a photo to a JPEG under the API's size limit and returns it as base64 (no data: prefix). */
async function screenshotBase64(file: File): Promise<string> {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const url = canvas.toDataURL("image/jpeg", 0.82);
  return url.slice(url.indexOf(",") + 1);
}

function PaidForm({
  token,
  tracking,
  onDone,
}: {
  token: string;
  tracking: Tracking;
  onDone: (info: Info) => void;
}) {
  // What the family can still report: the balance less reports the studio hasn't checked yet.
  const pending = tracking.reports
    .filter((r) => r.status === "pending")
    .reduce((sum, r) => sum + r.amount_paise, 0);
  const open = Math.max(0, tracking.balance_paise - pending);
  const suggest = (id: string) => {
    const item = tracking.plan.find((i) => i.id === id);
    const due = item ? Math.min(item.amount_paise - item.paid_paise, open) : open;
    return due > 0 ? paiseToRupeesInput(due) : "";
  };
  const next = tracking.plan.find((i) => i.status !== "paid");
  const [itemId, setItemId] = useState(next?.id ?? "");
  const [name, setName] = useState("");
  const [amount, setAmount] = useState(() => suggest(next?.id ?? ""));
  const [paidOn, setPaidOn] = useState(todayIso());
  const [method, setMethod] = useState<S["PaymentReportIn"]["method"]>("upi");
  const [reference, setReference] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [key] = useState(() => crypto.randomUUID());
  const send = useMutation({
    mutationFn: async () => {
      const paise = rupeesToPaise(amount);
      if (!paise) throw new Error("Enter the amount you paid.");
      return call(
        api.POST("/api/v1/share/{token}/paid", {
          params: { path: { token } },
          body: {
            submission_key: key,
            plan_item_id: itemId || null,
            name: name.trim(),
            amount_paise: paise,
            paid_on: paidOn,
            method,
            reference: reference.trim() || null,
            screenshot: file ? await screenshotBase64(file) : null,
          },
        }),
      );
    },
    onSuccess: onDone,
  });
  const needsProof = method !== "cash" && !reference.trim() && !file;

  return (
    <form
      className="border-line space-y-4 border-t pt-4"
      onSubmit={(e) => {
        e.preventDefault();
        send.mutate();
      }}
    >
      <h3 className="text-subsection font-semibold">Tell the studio you&apos;ve paid</h3>
      {tracking.plan.length ? (
        <div className="space-y-1.5">
          <Label htmlFor="paid-item">Paying for</Label>
          <NativeSelect
            id="paid-item"
            className="h-11"
            value={itemId}
            onChange={(e) => {
              setItemId(e.target.value);
              setAmount(suggest(e.target.value));
            }}
          >
            {tracking.plan
              .filter((i) => i.status !== "paid")
              .map((i) => (
                <option key={i.id} value={i.id}>
                  {i.label}
                </option>
              ))}
            <option value="">Something else</option>
          </NativeSelect>
        </div>
      ) : null}
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="paid-name">Your name</Label>
          <Input
            id="paid-name"
            autoComplete="name"
            className="h-11"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="paid-amount">Amount paid</Label>
          <Input
            id="paid-amount"
            inputMode="decimal"
            className="h-11 tabular-nums"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="paid-on">Paid on</Label>
          <Input
            id="paid-on"
            type="date"
            className="h-11"
            max={todayIso()}
            value={paidOn}
            onChange={(e) => setPaidOn(e.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="paid-method">How</Label>
          <NativeSelect
            id="paid-method"
            className="h-11"
            value={method}
            onChange={(e) => setMethod(e.target.value as S["PaymentReportIn"]["method"])}
          >
            {METHODS.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label}
              </option>
            ))}
          </NativeSelect>
        </div>
      </div>
      {method !== "cash" ? (
        <>
          <div className="space-y-1.5">
            <Label htmlFor="paid-ref">Transaction reference (UTR)</Label>
            <Input
              id="paid-ref"
              className="h-11"
              maxLength={120}
              value={reference}
              onChange={(e) => setReference(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="paid-shot">Or a screenshot of the payment</Label>
            <Input
              id="paid-shot"
              type="file"
              accept="image/png,image/jpeg"
              className="h-11"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </div>
        </>
      ) : null}
      {send.isError ? (
        <p role="alert" className="text-danger text-sm">
          {send.error instanceof ApiError || send.error instanceof Error
            ? send.error.message
            : "Couldn't send just now. Try again."}
        </p>
      ) : null}
      <Button
        type="submit"
        className="h-11 w-full"
        disabled={name.trim().length < 2 || !amount || needsProof || send.isPending}
      >
        {send.isPending ? "Sending…" : "Send to the studio"}
      </Button>
      <p className="text-ink-muted text-caption">
        The studio checks it against their account and then records it with a receipt.
      </p>
    </form>
  );
}

/**
 * The family's page for a booked wedding: what's planned, what's paid and still due, the studio's
 * PDFs, what's being delivered and the gallery. No sign-in, no contract. "I've paid" only tells the
 * studio; nothing counts as paid until they confirm it.
 */
export function WeddingTracker({
  token,
  info,
  tracking,
  onUpdate,
}: {
  token: string;
  info: Info;
  tracking: Tracking;
  onUpdate: (info: Info) => void;
}) {
  const [paying, setPaying] = useState(false);
  const [sent, setSent] = useState(false);
  const today = todayIso();
  const upcoming = tracking.functions.filter((f) => f.event_date && f.event_date >= today);
  const nextFn = upcoming[0];
  const toGo = countdown(nextFn?.event_date ?? tracking.first_date);
  const phone = (tracking.studio_phone ?? "").replace(/\D/g, "");
  const done = tracking.status === "completed";

  return (
    <div className="space-y-6">
      <header className="space-y-2">
        <p className="text-ink-soft text-sm">{info.studio_name}</p>
        <h1 className="text-title font-semibold text-balance">{tracking.couple || tracking.title}</h1>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <Badge variant="success">{done ? "Completed" : "Booking confirmed"}</Badge>
          <span className="text-ink-soft">Booking {tracking.number}</span>
          {toGo ? <span className="text-champagne-deep font-medium">{toGo}</span> : null}
        </div>
        {phone ? (
          <div className="flex gap-2 pt-2">
            <a
              className={buttonVariants({ variant: "outline", className: "h-11 flex-1" })}
              href={`https://wa.me/${phone}`}
              target="_blank"
              rel="noopener noreferrer"
            >
              <WhatsAppIcon className="size-4" aria-hidden /> WhatsApp
            </a>
            <a
              className={buttonVariants({ variant: "outline", className: "h-11 flex-1" })}
              href={`tel:+${phone}`}
            >
              <Phone className="size-4" aria-hidden /> Call
            </a>
          </div>
        ) : null}
      </header>

      {nextFn ? (
        <section aria-labelledby="next-title" className={CARD}>
          <p id="next-title" className="text-ink-soft text-sm">
            Next up
          </p>
          <div className="flex items-baseline justify-between gap-3">
            <h2 className="text-section font-semibold">{nextFn.name}</h2>
            <p className="font-display text-2xl font-semibold tabular-nums">
              {formatDate(nextFn.event_date)}
            </p>
          </div>
          <p className="text-ink-soft text-sm">
            {[nextFn.time, nextFn.venue].filter(Boolean).join(", ") || "Time and venue to be confirmed"}
            {nextFn.tentative ? " (date pencilled in)" : ""}
          </p>
        </section>
      ) : null}

      <section aria-labelledby="pay-title" className={CARD}>
        <h2 id="pay-title" className="text-section font-semibold">
          Payments
        </h2>
        <dl className="grid grid-cols-3 gap-3 text-sm">
          <div>
            <dt className="text-ink-soft">Total</dt>
            <dd className="text-base font-medium tabular-nums">{formatPaise(tracking.total_paise)}</dd>
          </div>
          <div>
            <dt className="text-ink-soft">Received</dt>
            <dd className="text-success text-base font-medium tabular-nums">
              {formatPaise(tracking.received_paise)}
            </dd>
          </div>
          <div>
            <dt className="text-ink-soft">Balance</dt>
            <dd className="text-base font-medium tabular-nums">{formatPaise(tracking.balance_paise)}</dd>
          </div>
        </dl>
        {tracking.plan.length ? (
          <ul className="divide-line border-line divide-y border-t" aria-label="Payment plan">
            {tracking.plan.map((i) => (
              <li key={i.id} className="flex items-center justify-between gap-3 py-3 text-sm">
                <span>
                  <span className="font-medium">{i.label}</span>
                  <span className="text-ink-soft block">
                    {i.due_on ? `Due ${formatDate(i.due_on)}` : "No fixed date"}
                  </span>
                </span>
                <span className="flex flex-col items-end gap-1">
                  <span className="tabular-nums">{formatPaise(i.amount_paise)}</span>
                  <Badge variant={PLAN_STATUS[i.status].variant}>{planBadgeLabel(i)}</Badge>
                </span>
              </li>
            ))}
          </ul>
        ) : null}
        {tracking.reports.length ? (
          <ul className="space-y-2 text-sm" aria-label="Payments you told the studio about">
            {tracking.reports.map((r, n) => (
              <li key={n} className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-ink-soft">
                  {formatPaise(r.amount_paise)} on {formatDate(r.paid_on)}
                  {r.plan_label ? ` for ${r.plan_label}` : ""}
                </span>
                <Badge variant={REPORT_STATUS[r.status].variant}>{REPORT_STATUS[r.status].label}</Badge>
              </li>
            ))}
          </ul>
        ) : null}
        {sent ? (
          <p role="status" className="text-success flex items-center gap-2 text-sm">
            <CheckCircle2 className="size-4" aria-hidden /> Sent. {info.studio_name} will confirm it.
          </p>
        ) : null}
        {tracking.balance_paise > 0 ? (
          <>
            {tracking.upi_link ? (
              <div className="border-line space-y-3 rounded-xl border p-3">
                <p className="text-ink text-sm">
                  {tracking.upi_label ? `Next: ${tracking.upi_label}, ` : "Balance: "}
                  <span className="font-semibold tabular-nums">
                    {formatPaise(tracking.upi_amount_paise ?? tracking.balance_paise)}
                  </span>
                </p>
                {tracking.upi_qr ? (
                  // eslint-disable-next-line @next/next/no-img-element -- an inline data URI, not a remote image
                  <img
                    src={tracking.upi_qr}
                    alt={`UPI QR code to pay ${formatPaise(tracking.upi_amount_paise ?? tracking.balance_paise)}`}
                    className="bg-surface mx-auto size-40 rounded-lg"
                  />
                ) : null}
                <a className={buttonVariants({ className: "h-11 w-full" })} href={tracking.upi_link}>
                  Pay {formatPaise(tracking.upi_amount_paise ?? tracking.balance_paise)} with UPI
                </a>
                <p className="text-ink-muted text-caption text-center">
                  Scan the code with any UPI app, or tap the button on your phone.
                </p>
              </div>
            ) : null}
            {tracking.upi_id || tracking.bank_details ? (
              <div className="bg-surface-sunken text-ink-soft space-y-1 rounded-lg p-3 text-sm">
                {tracking.upi_id ? <p>UPI ID: {tracking.upi_id}</p> : null}
                {tracking.bank_details ? (
                  <p className="whitespace-pre-line">{tracking.bank_details}</p>
                ) : null}
              </div>
            ) : null}
            {paying ? (
              <PaidForm
                token={token}
                tracking={tracking}
                onDone={(data) => {
                  onUpdate(data);
                  setPaying(false);
                  setSent(true);
                }}
              />
            ) : (
              <Button
                variant="outline"
                className="h-11 w-full"
                onClick={() => {
                  setPaying(true);
                  setSent(false);
                }}
              >
                I&apos;ve paid
              </Button>
            )}
          </>
        ) : null}
      </section>

      {tracking.functions.length ? (
        <section aria-labelledby="schedule-title" className={CARD}>
          <h2 id="schedule-title" className="text-section font-semibold">
            Schedule
          </h2>
          <ul className="divide-line divide-y">
            {tracking.functions.map((f, n) => (
              <li key={n} className="flex gap-3 py-3 text-sm first:pt-0 last:pb-0">
                <CalendarDays className="text-burgundy mt-0.5 size-4 shrink-0" aria-hidden />
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{f.name}</p>
                  <p className="text-ink-soft">
                    {f.event_date ? formatDate(f.event_date) : "Date to be decided"}
                    {f.tentative ? " (pencilled in)" : ""}
                    {f.time ? `, ${f.time}` : ""}
                  </p>
                  {f.venue ? (
                    f.map_url ? (
                      <a
                        className="text-burgundy inline-flex items-center gap-1 underline-offset-4 hover:underline"
                        href={f.map_url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        <MapPin className="size-3.5" aria-hidden /> {f.venue}
                      </a>
                    ) : (
                      <p className="text-ink-soft">{f.venue}</p>
                    )
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {tracking.documents.length ? (
        <section aria-labelledby="docs-title" className={CARD}>
          <h2 id="docs-title" className="text-section font-semibold">
            Documents
          </h2>
          <ul className="space-y-2">
            {tracking.documents.map((d) => (
              <li key={d.url}>
                <a
                  href={d.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="hover:bg-surface-sunken border-line flex min-h-11 items-center gap-3 rounded-lg border px-3 py-2 text-sm"
                >
                  <FileText className="text-burgundy size-4 shrink-0" aria-hidden />
                  <span className="min-w-0 flex-1">
                    <span className="font-medium">{d.label}</span>
                    {d.detail || d.amount_paise != null ? (
                      <span className="text-ink-soft block tabular-nums">
                        {d.amount_paise != null ? formatPaise(d.amount_paise) : d.detail}
                      </span>
                    ) : null}
                  </span>
                </a>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {tracking.deliverables.length ? (
        <section aria-labelledby="deliver-title" className={CARD}>
          <h2 id="deliver-title" className="text-section font-semibold">
            What you&apos;ll receive
          </h2>
          <ul className="divide-line divide-y">
            {tracking.deliverables.map((d, n) => (
              <li
                key={n}
                className="flex items-start justify-between gap-3 py-3 text-sm first:pt-0 last:pb-0"
              >
                <span className="min-w-0">
                  <span className="font-medium">{d.name}</span>
                  {d.due_on ? (
                    <span className="text-ink-soft block">Expected {formatDate(d.due_on)}</span>
                  ) : null}
                  {d.note ? <span className="text-ink-soft block">{d.note}</span> : null}
                  {d.link ? (
                    <a
                      className="text-burgundy underline-offset-4 hover:underline"
                      href={d.link}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Open
                    </a>
                  ) : null}
                </span>
                <Badge variant={d.status === "delivered" ? "success" : "neutral"}>{d.status_label}</Badge>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {tracking.gallery_url ? (
        <a
          href={tracking.gallery_url}
          className={buttonVariants({ variant: "outline", className: "h-12 w-full text-base" })}
        >
          <Images className="size-5" aria-hidden /> Open your gallery
        </a>
      ) : null}

      {tracking.review_url ? (
        <section aria-labelledby="review-title" className={CARD}>
          <h2 id="review-title" className="text-subsection font-semibold">
            Enjoyed working with {info.studio_name}?
          </h2>
          <p className="text-ink-soft text-sm">
            A short review helps other families find them. Entirely optional.
          </p>
          <a
            href={tracking.review_url}
            target="_blank"
            rel="noopener noreferrer"
            className={buttonVariants({ variant: "outline", className: "h-11 w-full" })}
          >
            <Star className="size-4" aria-hidden /> Write a review
          </a>
        </section>
      ) : null}

      {tracking.studio_email ? (
        <p className="text-ink-muted text-caption text-center">
          Questions? Write to{" "}
          <a className="underline-offset-4 hover:underline" href={`mailto:${tracking.studio_email}`}>
            {tracking.studio_email}
          </a>
        </p>
      ) : null}
    </div>
  );
}
