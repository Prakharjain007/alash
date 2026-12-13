"use client";

import { AlertTriangle, FilePlus2, PenLine } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { FileDrop } from "@/components/shared/file-drop";
import { Field } from "@/components/shared/form-layout";
import { RowActions } from "@/components/shared/row-actions";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { useLetterheadGuard } from "@/features/billing/letterhead-banner";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/native-select";
import { useCan } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { formatDate, formatDateTime, formatPaise } from "@/lib/format";

import {
  QUOTE_FILE_ACCEPT,
  quoteFileError,
  uploadQuotationFile,
  useBuildQuotation,
  useLockStatus,
  useAgreeQuotation,
  useMarkQuoteSent,
  useQuotations,
  useRefreshBilling,
  useReviseQuotation,
} from "./api";
import { DuplicateQuoteDialog } from "./duplicate-quote";
import { QuoteMaker } from "./quote-editor";
import { ExtendDialog, ValidityNotice } from "./quote-validity";
import { quoteProblems } from "./quote-totals";
import { kindLabel, quoteStatus } from "./quote-status";
import { UnlockForm } from "./billing-gate";
import { ShareDialog } from "./share-button";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

/** Uploads a PDF/JPG/PNG to this booking's quotation (the first upload creates it). */
function useUploadToBooking(booking: S["OrderOut"]) {
  const refresh = useRefreshBilling();
  const [busy, setBusy] = useState(false);
  async function upload(file: File) {
    const bad = quoteFileError(file);
    if (bad) return void toast.error(bad);
    setBusy(true);
    try {
      const key = await uploadQuotationFile(file);
      const q = await call(
        api.POST("/api/v1/billing/quotations", {
          body: {
            client_id: booking.client.id,
            order_id: booking.id,
            title: `Quotation for ${booking.title}`,
            key,
            amount_paise: booking.total_amount_paise || null,
            note: file.name.slice(0, 300),
          },
        }),
      );
      refresh();
      toast.success(
        q.current_version > 1 ? `Uploaded as version ${q.current_version}` : "Quotation uploaded",
      );
    } catch (e) {
      showError(e, "The upload didn't finish. Try again.");
    } finally {
      setBusy(false);
    }
  }
  return { upload, busy };
}

function Start({ booking, onOpenMaker }: { booking: S["OrderOut"]; onOpenMaker: () => void }) {
  const build = useBuildQuotation();
  const letterhead = useLetterheadGuard("quotation");
  const { upload, busy } = useUploadToBooking(booking);
  // Other bookings' quotations made in the app, to start this one from (like duplicating it).
  const others = (useQuotations({}).data ?? []).filter((q) => q.content && q.order_id !== booking.id);
  const [copyFrom, setCopyFrom] = useState("");
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <Panel className="flex flex-col gap-3">
        <span className="bg-champagne-subtle text-burgundy flex size-10 items-center justify-center rounded-xl">
          <PenLine className="size-5" aria-hidden />
        </span>
        <div>
          <h3 className="text-subsection font-semibold">Make a quotation</h3>
          <p className="text-ink-soft mt-1 text-sm">
            Starts with this booking&apos;s {booking.functions.length}{" "}
            {booking.functions.length === 1 ? "function" : "functions"}, dates and venues, and the package
            price. Add what&apos;s included and the prices, then send it as a PDF.
          </p>
        </div>
        {others.length > 0 ? (
          <Field
            label="Start from"
            htmlFor="quote-copy-from"
            hint="Copies what's included, the discount, add-ons, notes, terms and layout. Dates, venues and the price stay this booking's."
          >
            <NativeSelect id="quote-copy-from" value={copyFrom} onChange={(e) => setCopyFrom(e.target.value)}>
              <option value="">A new quotation</option>
              {others.slice(0, 50).map((q) => (
                <option key={q.id} value={q.id}>
                  {q.title}
                  {q.number ? ` (${q.number})` : ""}
                </option>
              ))}
            </NativeSelect>
          </Field>
        ) : null}
        <Button
          className="mt-auto w-fit"
          state={build.status}
          disabled={build.isPending}
          onClick={() =>
            letterhead.guard(() =>
              build.mutate(
                { orderId: booking.id, copyFrom },
                {
                  onSuccess: onOpenMaker,
                  onError: (e) => showError(e, "Couldn't start the quotation."),
                },
              ),
            )
          }
        >
          {build.isPending ? "Starting…" : "Make quotation"}
        </Button>
        {letterhead.dialog}
      </Panel>
      <Panel className="flex flex-col gap-3">
        <span className="bg-champagne-subtle text-burgundy flex size-10 items-center justify-center rounded-xl">
          <FilePlus2 className="size-5" aria-hidden />
        </span>
        <div>
          <h3 className="text-subsection font-semibold">Upload one you already have</h3>
          <p className="text-ink-soft mt-1 text-sm">
            Designed in Canva or Word, or a photo of a printed quote.
          </p>
        </div>
        <FileDrop
          accept={QUOTE_FILE_ACCEPT}
          label="Drop the quotation here, or choose a file"
          hint="PDF, JPG or PNG, up to 10 MB"
          busy={busy}
          onFile={(f) => void upload(f)}
          className="mt-auto"
        />
      </Panel>
    </div>
  );
}

function Versions({ q }: { q: S["QuotationOut"] }) {
  return (
    <Panel flush>
      <ul className="divide-line divide-y" aria-label="Versions">
        {q.versions.map((v) => (
          <li
            key={v.version}
            className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-5 py-3"
          >
            <div className="min-w-0">
              <p className="text-ink text-sm font-medium">
                Version {v.version}
                <span className="text-ink-soft font-normal">, {kindLabel(v.kind)}</span>
              </p>
              <p className="text-ink-muted text-caption">
                {v.sent_at
                  ? `Sent ${formatDateTime(v.sent_at)}`
                  : `Made ${formatDateTime(v.created_at)}, not sent`}
                {v.note ? `. ${v.note}` : ""}
              </p>
            </div>
            <div className="flex items-center gap-3">
              {q.accepted_version === v.version ? <Badge variant="success">Agreed</Badge> : null}
              {q.client_accepted_version === v.version && q.client_accepted_at ? (
                <Badge variant="info">
                  Accepted online by {q.client_accepted_name}, {formatDate(q.client_accepted_at)}
                </Badge>
              ) : null}
              {v.total_paise ? (
                <span className="text-ink text-sm tabular-nums">{formatPaise(v.total_paise)}</span>
              ) : null}
              <a
                href={v.download_url}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonVariants({ variant: "ghost", size: "sm" })}
              >
                Open
              </a>
            </div>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

/** What the family said on the quotation link: their acceptance and the changes they asked for,
 * with the studio's final step (confirm the agreed version). */
function ClientResponse({ q, manage }: { q: S["QuotationOut"]; manage: boolean }) {
  const agree = useAgreeQuotation(q.id);
  const accepted = q.client_accepted_version;
  if (!accepted && q.client_comments.length === 0) return null;
  return (
    <Section
      id="bq-client"
      title="From the family"
      description="What they said on the quotation link. They only ever see versions you sent."
    >
      <Panel className="space-y-4">
        {accepted ? (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-ink text-sm">
              <span className="font-medium">{q.client_accepted_name}</span> accepted version {accepted}
              {q.client_accepted_at ? ` on ${formatDate(q.client_accepted_at)}` : ""}.
              {q.accepted_version === accepted ? " You confirmed it as agreed." : ""}
            </p>
            {manage && q.accepted_version !== accepted ? (
              <Button
                state={agree.status}
                disabled={agree.isPending}
                onClick={() =>
                  agree.mutate(accepted, {
                    onSuccess: () => toast.success(`Version ${accepted} is now the agreed quotation`),
                    onError: (e) => showError(e, "Couldn't confirm it."),
                  })
                }
              >
                Confirm version {accepted} as agreed
              </Button>
            ) : null}
          </div>
        ) : null}
        {q.client_comments.length ? (
          <ul className="divide-line divide-y" aria-label="Changes the family asked for">
            {q.client_comments.map((c) => (
              <li key={c.id} className="py-3 first:pt-0 last:pb-0">
                <p className="text-ink-muted text-caption">
                  {c.name}, {formatDateTime(c.created_at)}, on version {c.version}
                </p>
                <p className="text-ink mt-1 text-sm whitespace-pre-line">{c.body}</p>
              </li>
            ))}
          </ul>
        ) : null}
        {manage && q.client_comments.length ? (
          <p className="text-ink-muted text-caption">
            To answer a change, revise the quotation and send the new version; the family can then accept it.
          </p>
        ) : null}
      </Panel>
    </Section>
  );
}

function Current({
  booking,
  q,
  onOpenMaker,
  sharing,
  setSharing,
}: {
  booking: S["OrderOut"];
  q: S["QuotationOut"];
  onOpenMaker: () => void;
  /** The share window, held by the parent so the quotation maker's Send can open it too. */
  sharing: boolean;
  setSharing: (open: boolean) => void;
}) {
  const can = useCan();
  const manage = can("billing.manage");
  const refresh = useRefreshBilling();
  const revise = useReviseQuotation(q.id);
  const markSent = useMarkQuoteSent(q.id);
  const build = useBuildQuotation();
  const { upload, busy } = useUploadToBooking(booking);
  // A draft made in the app must be complete before it can be sent (the server checks too).
  const problems =
    q.editable && q.content
      ? quoteProblems({
          programs: (q.content.programs ?? []).map((p) => ({ services: p.services ?? [] })),
          packagePaise: q.content.package_price_paise ?? 0,
        })
      : [];
  const [extending, setExtending] = useState(false);
  const [copying, setCopying] = useState(false);
  const status = quoteStatus(q);
  const latest = q.versions[0];
  const booked = booking.status === "confirmed" || booking.status === "completed";
  const accepted = q.accepted_version ?? q.client_accepted_version;
  const fail = (fallback: string) => (e: unknown) => showError(e, fallback);

  return (
    <div className="space-y-4">
      <Panel className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0 space-y-1">
            <h3 className="font-display text-ink text-2xl leading-tight font-semibold">{q.title}</h3>
            <p className="flex flex-wrap items-center gap-2 text-sm">
              <Badge variant={status.variant}>{status.label}</Badge>
              <span className="text-ink-soft">
                {q.number ? `${q.number}, version` : "Version"} {q.current_version},{" "}
                {kindLabel(latest.kind).toLowerCase()}
              </span>
            </p>
          </div>
          <div className="text-right">
            <p className="font-display text-ink text-3xl font-semibold tabular-nums">
              {formatPaise(q.totals?.total_paise ?? q.amount_paise)}
            </p>
            {(q.valid_until ?? q.content?.valid_until) ? (
              <p className="text-ink-muted text-caption">
                Valid until{" "}
                <span className="text-ink font-semibold">
                  {formatDate(q.valid_until ?? q.content?.valid_until)}
                </span>
              </p>
            ) : null}
          </div>
        </div>
        <ValidityNotice q={q} manage={manage} onExtend={() => setExtending(true)} />
        {q.out_of_date.length > 0 ? (
          <div
            role="status"
            className="border-warning/30 bg-warning-subtle rounded-lg border px-3 py-2 text-sm"
          >
            <p className="text-warning flex items-center gap-1.5 font-medium">
              <AlertTriangle className="size-4" aria-hidden />
              The booking changed after this quotation was sent
            </p>
            <ul className="text-ink mt-1 list-disc space-y-0.5 pl-5">
              {q.out_of_date.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
            {manage ? (
              <Button
                size="sm"
                className="mt-2"
                state={revise.status}
                disabled={revise.isPending}
                onClick={() =>
                  revise.mutate("Booking changed", {
                    onSuccess: (r) => {
                      toast.success(`Version ${r.current_version} started with the new details`);
                      onOpenMaker();
                    },
                    onError: fail("Couldn't start the update."),
                  })
                }
              >
                Update quotation
              </Button>
            ) : null}
          </div>
        ) : null}
        {manage ? (
          <div className="flex flex-wrap items-center gap-2">
            {q.editable ? (
              <Button onClick={onOpenMaker}>
                <PenLine className="size-4" aria-hidden /> Open quotation maker
              </Button>
            ) : null}
            <Button
              variant={q.editable ? "outline" : "default"}
              disabled={problems.length > 0}
              onClick={() => setSharing(true)}
            >
              <WhatsAppIcon className="size-4" aria-hidden />
              {latest.sent_at ? "Send to client again" : `Send version ${q.current_version} to client`}
            </Button>
            <a
              href={latest.download_url}
              target="_blank"
              rel="noopener noreferrer"
              className={buttonVariants({ variant: "outline" })}
            >
              {q.editable ? "Preview PDF" : "Open"}
            </a>
            {!q.editable && latest.kind === "built" && q.out_of_date.length === 0 ? (
              <Button
                variant="outline"
                state={revise.status}
                disabled={revise.isPending}
                onClick={() =>
                  revise.mutate(null, {
                    onSuccess: (r) => {
                      toast.success(`Version ${r.current_version} started`);
                      onOpenMaker();
                    },
                    onError: fail("Couldn't start a revision."),
                  })
                }
              >
                Revise
              </Button>
            ) : null}
            {latest.kind !== "built" ? (
              <Button
                variant="outline"
                state={build.status}
                disabled={build.isPending}
                onClick={() =>
                  build.mutate(booking.id, {
                    onSuccess: onOpenMaker,
                    onError: fail("Couldn't start the quotation."),
                  })
                }
              >
                Make it in the app
              </Button>
            ) : null}
            {q.invoice_ids[0] ? (
              <Link
                href={`/billing/invoices/${q.invoice_ids[0]}`}
                className={buttonVariants({ variant: "outline" })}
              >
                View invoice
              </Link>
            ) : booked || accepted ? (
              <Link
                href={`/billing/invoices/new?client=${booking.client.id}&order=${booking.id}&quotation=${q.id}`}
                className={buttonVariants({ variant: "outline" })}
              >
                {accepted ? "Create invoice from accepted quote" : "Create invoice"}
              </Link>
            ) : null}
            <RowActions
              label="More quotation actions"
              actions={[
                {
                  label: "Extend the valid-until date",
                  hidden: !latest.sent_at || Boolean(q.accepted_version),
                  onSelect: () => setExtending(true),
                },
                {
                  label: "Copy to another booking",
                  hidden: latest.kind !== "built",
                  onSelect: () => setCopying(true),
                },
                {
                  label: "Mark as sent (shared another way)",
                  hidden: Boolean(latest.sent_at),
                  onSelect: () =>
                    markSent.mutate(undefined, {
                      onSuccess: () => toast.success("Marked as sent. This version is now locked."),
                      onError: fail("Couldn't mark it as sent."),
                    }),
                },
              ]}
            />
          </div>
        ) : null}
        {manage && q.editable ? (
          <p className="text-ink-muted text-caption">
            Sending locks this version and shares it. Changes after that become version{" "}
            {q.current_version + 1}, which the client can&apos;t see until you send it.
          </p>
        ) : null}
      </Panel>

      <ClientResponse q={q} manage={manage} />

      {manage && q.editable && problems.length > 0 ? (
        <p className="text-ink-soft text-sm" role="status">
          Before sending: {problems.join(", ").toLowerCase()}. Open the quotation maker to finish it.
        </p>
      ) : null}

      <Section
        id="bq-versions"
        title="Versions"
        description="Every version is kept. The family's link shows the newest version you sent."
      >
        {manage ? (
          <FileDrop
            accept={QUOTE_FILE_ACCEPT}
            label="Drop a revised file to add it as the next version"
            hint="PDF, JPG or PNG, up to 10 MB"
            busy={busy}
            onFile={(f) => void upload(f)}
          />
        ) : null}
        <Versions q={q} />
      </Section>

      {extending ? <ExtendDialog q={q} open onOpenChange={setExtending} /> : null}
      {copying ? (
        <DuplicateQuoteDialog q={q} currentOrderId={booking.id} open onOpenChange={setCopying} />
      ) : null}
      {sharing ? (
        <ShareDialog
          type="quotation"
          id={q.id}
          title={q.title}
          phone={booking.couple_phone ?? booking.client.phone}
          open
          onOpenChange={(open) => {
            if (!open) {
              setSharing(false);
              refresh();
            }
          }}
        />
      ) : null}
    </div>
  );
}

/** The booking's quotation: make it in the app or upload one, send it, revise it, invoice from it. */
export function BookingQuotation({ booking }: { booking: S["OrderOut"] }) {
  const can = useCan();
  const lock = useLockStatus(can("finance.read"));
  const unlocked = Boolean(lock.data && (!lock.data.passcode_set || lock.data.unlocked_until));
  const quotes = useQuotations({ order_id: booking.id }, can("finance.read") && unlocked);
  const [makerOpen, setMakerOpen] = useState(false);
  const [sharing, setSharing] = useState(false);
  if (!can("finance.read")) return null;
  if (lock.isPending) return null;
  // Unlock right here, like the Money tab, instead of a trip to the Billing page and back.
  if (!unlocked) return <UnlockForm inline />;
  const q = quotes.data?.[0];
  const canMake = can("billing.manage");
  const description =
    booking.status === "quoted"
      ? "This booking is a query. Send the quotation; when the family agrees, use Mark as booked at the top."
      : "Optional for a booked wedding. Add one any time; every version is kept.";
  return (
    <Section id="bq" title="Quotation" description={description}>
      {quotes.isPending ? <RowsSkeleton rows={3} /> : null}
      {quotes.isError ? <ErrorState error={quotes.error} onRetry={() => quotes.refetch()} /> : null}
      {quotes.data && !q ? (
        can("billing.manage") ? (
          <Start booking={booking} onOpenMaker={() => setMakerOpen(true)} />
        ) : (
          <Panel>
            <p className="text-ink-soft text-sm">No quotation yet.</p>
          </Panel>
        )
      ) : null}
      {q ? (
        <Current
          booking={booking}
          q={q}
          onOpenMaker={() => setMakerOpen(true)}
          sharing={sharing}
          setSharing={setSharing}
        />
      ) : null}
      {canMake && q && q.editable && q.content ? (
        <QuoteMaker
          key={`${q.id}-${q.current_version}`}
          quotation={q}
          open={makerOpen}
          onOpenChange={setMakerOpen}
          onSend={() => {
            setMakerOpen(false);
            setSharing(true);
          }}
        />
      ) : null}
    </Section>
  );
}
