"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { PoweredBy } from "@/components/layout/brand";
import { CalendarClock, CheckCircle2, FileText } from "lucide-react";
import { useState } from "react";

import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";

import { WebQuote } from "./web-quote";
import { WeddingTracker } from "./wedding-tracker";

/**
 * The page a family opens from a quotation or booking link. Once the wedding is booked it becomes
 * their tracking page (WeddingTracker). Before that, from a quotation link: read the version the studio sent, then accept it
 * or ask for changes. Both tell the studio. Accepting records their name and the time; it is not a
 * signature or a payment, and the studio confirms the agreed version and the booking itself.
 * Drafts the studio is still editing never show here.
 */
export function QuoteAccept({ token }: { token: string }) {
  const qc = useQueryClient();
  const key = ["share", token] as const;
  const info = useQuery({
    queryKey: key,
    queryFn: () => call(api.GET("/api/v1/share/{token}/info", { params: { path: { token } } })),
    retry: false,
  });
  const [name, setName] = useState("");
  const accept = useMutation({
    mutationFn: () =>
      call(
        api.POST("/api/v1/share/{token}/accept", {
          params: { path: { token } },
          body: { name: name.trim() },
        }),
      ),
    onSuccess: (data) => qc.setQueryData(key, data),
  });
  const [note, setNote] = useState("");
  const [changeName, setChangeName] = useState("");
  const ask = useMutation({
    mutationFn: () =>
      call(
        api.POST("/api/v1/share/{token}/comments", {
          params: { path: { token } },
          body: { name: changeName.trim(), body: note.trim() },
        }),
      ),
    onSuccess: (data) => {
      qc.setQueryData(key, data);
      setNote("");
    },
  });

  return (
    <main id="main" className="bg-paper text-ink min-h-dvh px-4 py-10 sm:py-16">
      <div
        className={`mx-auto w-full space-y-6 ${info.data?.web_quote && !info.data.tracking ? "max-w-2xl" : "max-w-lg"}`}
      >
        {info.isPending ? <RowsSkeleton rows={3} /> : null}
        {info.isError ? <ErrorState error={info.error} /> : null}
        {info.data?.tracking ? (
          <WeddingTracker
            token={token}
            info={info.data}
            tracking={info.data.tracking}
            onUpdate={(data) => qc.setQueryData(key, data)}
          />
        ) : info.data ? (
          <>
            <header className={info.data.web_quote ? "sr-only" : "space-y-1"}>
              <p className="text-ink-soft text-sm">{info.data.studio_name}</p>
              <h1 className="text-title font-semibold text-balance">{info.data.title}</h1>
              {info.data.version ? (
                <p className="text-ink-soft text-sm">
                  {info.data.number ? `Quotation ${info.data.number}, version` : "Version"}{" "}
                  {info.data.version}
                </p>
              ) : null}
            </header>

            {info.data.payment_summary && (
              <section className="space-y-3 rounded-xl border p-4">
                <h2 className="font-semibold">{info.data.payment_summary}</h2>
                {info.data.bank_details && <p className="whitespace-pre-line">{info.data.bank_details}</p>}
                {info.data.upi_link && (
                  <a className={buttonVariants()} href={info.data.upi_link}>
                    Pay with UPI
                  </a>
                )}
              </section>
            )}
            {info.data.web_quote ? <WebQuote quote={info.data.web_quote} pdfUrl={info.data.pdf_url} /> : null}
            {!info.data.web_quote && (info.data.version || info.data.document_type !== "quotation") ? (
              <a
                href={info.data.pdf_url}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonVariants({ variant: "outline", className: "h-12 w-full text-base" })}
              >
                <FileText className="size-5" aria-hidden /> Read the {info.data.document_type}
              </a>
            ) : null}

            {info.data.document_type === "quotation" ? (
              <section
                aria-labelledby="accept-title"
                className="bg-surface border-line shadow-card space-y-4 rounded-2xl border p-5 sm:p-6"
              >
                {!info.data.version ? (
                  <p id="accept-title" className="text-ink-soft text-sm">
                    {info.data.studio_name} hasn&apos;t sent this quotation yet. You can accept it once they
                    do.
                  </p>
                ) : info.data.expired && !(info.data.accepted_version && !info.data.can_accept) ? (
                  <div role="status" className="flex items-start gap-3">
                    <CalendarClock className="text-warning mt-0.5 size-5 shrink-0" aria-hidden />
                    <div>
                      <h2 id="accept-title" className="text-subsection font-sans font-semibold">
                        This quote has expired
                      </h2>
                      <p className="text-ink-soft text-sm">
                        {info.data.valid_until
                          ? `It was valid until ${formatDate(info.data.valid_until)}. `
                          : ""}
                        Ask {info.data.studio_name} to renew it, then you can accept it here.
                      </p>
                    </div>
                  </div>
                ) : info.data.accepted_version && !info.data.can_accept ? (
                  <div role="status" className="flex items-start gap-3">
                    <CheckCircle2 className="text-success mt-0.5 size-5 shrink-0" aria-hidden />
                    <div>
                      <h2 id="accept-title" className="text-subsection font-sans font-semibold">
                        Accepted
                      </h2>
                      <p className="text-ink-soft text-sm">
                        {info.data.accepted_name} accepted version {info.data.accepted_version}
                        {info.data.accepted_at ? ` on ${formatDate(info.data.accepted_at)}` : ""}.{" "}
                        {info.data.studio_name} has been told and will confirm your booking.
                      </p>
                    </div>
                  </div>
                ) : (
                  <form
                    className="space-y-4"
                    onSubmit={(e) => {
                      e.preventDefault();
                      accept.mutate();
                    }}
                  >
                    <div>
                      <h2 id="accept-title" className="text-subsection font-sans font-semibold">
                        Happy with this quotation?
                      </h2>
                      <p className="text-ink-soft text-sm">
                        {info.data.accepted_version
                          ? `You accepted version ${info.data.accepted_version}. The studio has since sent version ${info.data.version}.`
                          : `Accept it here and ${info.data.studio_name} will be told straight away.`}{" "}
                        This isn&apos;t a contract or a payment.
                      </p>
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="accept-name">Your name</Label>
                      <Input
                        id="accept-name"
                        autoComplete="name"
                        className="h-11"
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                      />
                    </div>
                    {accept.isError ? (
                      <p role="alert" className="text-danger text-sm">
                        {accept.error instanceof ApiError
                          ? accept.error.message
                          : "Couldn't accept just now. Try again."}
                      </p>
                    ) : null}
                    <Button
                      type="submit"
                      className="h-11 w-full"
                      disabled={name.trim().length < 2 || accept.isPending}
                    >
                      {accept.isPending ? "Accepting…" : `Accept version ${info.data.version}`}
                    </Button>
                  </form>
                )}
              </section>
            ) : null}

            {info.data.document_type === "quotation" && info.data.version ? (
              <section
                aria-labelledby="changes-title"
                className="bg-surface border-line shadow-card space-y-4 rounded-2xl border p-5 sm:p-6"
              >
                <div>
                  <h2 id="changes-title" className="text-subsection font-sans font-semibold">
                    Want something changed?
                  </h2>
                  <p className="text-ink-soft text-sm">
                    Tell {info.data.studio_name} what to change. They&apos;ll send a new version here for you
                    to accept.
                  </p>
                </div>
                {info.data.comments.length ? (
                  <ul className="divide-line divide-y" aria-label="Changes you asked for">
                    {info.data.comments.map((c) => (
                      <li key={c.id} className="py-3 first:pt-0">
                        <p className="text-ink-muted text-caption">
                          {c.name}, {formatDate(c.created_at)}, on version {c.version}
                        </p>
                        <p className="text-ink mt-1 text-sm whitespace-pre-line">{c.body}</p>
                      </li>
                    ))}
                  </ul>
                ) : null}
                <form
                  className="space-y-4"
                  onSubmit={(e) => {
                    e.preventDefault();
                    ask.mutate();
                  }}
                >
                  <div className="space-y-1.5">
                    <Label htmlFor="change-name">Your name</Label>
                    <Input
                      id="change-name"
                      autoComplete="name"
                      className="h-11"
                      value={changeName}
                      onChange={(e) => setChangeName(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="change-note">What should change</Label>
                    <Textarea
                      id="change-note"
                      rows={4}
                      maxLength={2000}
                      placeholder="e.g. Add drone coverage for the sangeet"
                      value={note}
                      onChange={(e) => setNote(e.target.value)}
                    />
                  </div>
                  {ask.isError ? (
                    <p role="alert" className="text-danger text-sm">
                      {ask.error instanceof ApiError
                        ? ask.error.message
                        : "Couldn't send just now. Try again."}
                    </p>
                  ) : null}
                  <Button
                    type="submit"
                    variant="outline"
                    className="h-11 w-full"
                    disabled={changeName.trim().length < 2 || note.trim().length < 2 || ask.isPending}
                  >
                    {ask.isPending ? "Sending…" : "Send to the studio"}
                  </Button>
                </form>
              </section>
            ) : null}
          </>
        ) : null}
      </div>
      {info.data ? <PoweredBy className="text-ink-soft mt-6" whiteLabel={info.data.white_label} /> : null}
    </main>
  );
}
