"use client";

import { useQueryClient } from "@tanstack/react-query";
import { ArrowRight, ArrowUp, MessageCircle, PencilLine } from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";
import { cn } from "@/lib/utils";

type Message = { from: "you" | "assistant"; text: string };
type Proposal = components["schemas"]["Proposal"];

const LANGUAGES = {
  auto: "Match my question",
  en: "English",
  hi: "हिन्दी (Hindi)",
  ta: "தமிழ் (Tamil)",
  te: "తెలుగు (Telugu)",
  kn: "ಕನ್ನಡ (Kannada)",
  ml: "മലയാളം (Malayalam)",
  hinglish: "Hinglish",
  tanglish: "Tanglish",
  tenglish: "Tenglish",
  kanglish: "Kanglish",
  manglish: "Manglish",
} as const;

type ResponseLanguage = keyof typeof LANGUAGES;

const EXAMPLES = ["What bookings are coming up?", "What tasks are open?"];

export function StudioAssistant({ compact = false }: { compact?: boolean }) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [language, setLanguage] = useState<ResponseLanguage>("auto");
  const [messages, setMessages] = useState<Message[]>([]);
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [pending, setPending] = useState<"chat" | "apply" | null>(null);
  const [error, setError] = useState("");
  const list = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const reviewHeading = useRef<HTMLHeadingElement>(null);
  const questionId = useId();
  const languageId = useId();
  const request = useRef<AbortController | null>(null);
  const queries = useQueryClient();

  useEffect(() => {
    const element = list.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [messages, open, proposal, error]);

  useEffect(() => {
    if (open && proposal && !pending) reviewHeading.current?.focus();
  }, [open, pending, proposal]);

  useEffect(() => () => request.current?.abort(), []);

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = draft.trim();
    if (!message || request.current || proposal) return;
    const controller = new AbortController();
    request.current = controller;
    setError("");
    setPending("chat");
    try {
      const result = await call(
        api.POST("/api/v1/assistant/chat", {
          body: { message, language },
          signal: controller.signal,
        }),
      );
      if (controller.signal.aborted) return;
      setMessages((previous) => [
        ...previous,
        { from: "you", text: message },
        { from: "assistant", text: result.answer },
      ]);
      setProposal(result.proposal ?? null);
      setDraft("");
    } catch (failure) {
      if (!controller.signal.aborted) {
        setError(failure instanceof ApiError ? failure.message : "Couldn’t get an answer. Try again.");
      }
    } finally {
      request.current = null;
      if (!controller.signal.aborted) setPending(null);
    }
  }

  async function apply() {
    if (!proposal || request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setError("");
    setPending("apply");
    try {
      const result = await call(
        api.POST("/api/v1/assistant/apply", {
          body: { token: proposal.token },
          signal: controller.signal,
        }),
      );
      if (controller.signal.aborted) return;
      setMessages((previous) => [...previous, { from: "assistant", text: result.answer }]);
      setProposal(null);
      void queries.invalidateQueries();
    } catch (failure) {
      if (controller.signal.aborted) return;
      if (failure instanceof ApiError && [400, 401, 403, 404, 409, 410, 422].includes(failure.status)) {
        setProposal(null);
      }
      setError(failure instanceof ApiError ? failure.message : "Couldn’t apply the changes. Try again.");
    } finally {
      request.current = null;
      if (!controller.signal.aborted) setPending(null);
    }
  }

  function discard() {
    setProposal(null);
    setError("");
  }

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger
        render={
          <Button
            type="button"
            variant="ghost"
            size={compact ? "icon" : "default"}
            aria-label="Studio assistant"
            className={cn(
              "text-paper hover:text-paper hover:bg-white/10",
              !compact && "w-full justify-start border border-white/15 px-3",
            )}
          />
        }
      >
        <MessageCircle aria-hidden className="size-4" />
        {compact ? null : "Studio assistant"}
      </SheetTrigger>

      <SheetContent
        className="bg-paper text-ink min-h-0 gap-0 data-[side=right]:w-full data-[side=right]:sm:max-w-lg"
        initialFocus={proposal ? reviewHeading : input}
      >
        <header className="border-line space-y-1 border-b px-5 py-4 pr-14">
          <SheetTitle className="text-ink">Studio assistant</SheetTitle>
          <SheetDescription className="text-ink-soft">
            Ask about your studio’s work or request a change.
          </SheetDescription>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1 pt-2">
            <label htmlFor={languageId} className="text-ink-soft text-xs font-medium">
              Reply in
            </label>
            <select
              id={languageId}
              value={language}
              disabled={pending !== null || proposal !== null}
              onChange={(event) => setLanguage(event.target.value as ResponseLanguage)}
              className="border-line bg-surface text-ink focus-visible:ring-ring min-h-9 rounded-md border px-2 text-sm focus-visible:ring-2 disabled:opacity-50"
            >
              {Object.entries(LANGUAGES).map(([value, name]) => (
                <option key={value} value={value}>
                  {name}
                </option>
              ))}
            </select>
          </div>
        </header>

        <div ref={list} className="min-h-0 flex-1 overflow-y-auto px-5 py-5">
          {messages.length === 0 ? (
            <div className="space-y-3">
              <p className="text-ink-soft text-sm">Try a question</p>
              <div className="flex flex-wrap gap-2">
                {EXAMPLES.map((example) => (
                  <Button
                    key={example}
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={pending !== null}
                    onClick={() => {
                      setDraft(example);
                      input.current?.focus();
                    }}
                  >
                    {example}
                  </Button>
                ))}
              </div>
            </div>
          ) : null}

          <div role="log" aria-label="Assistant conversation" className="space-y-4">
            {messages.map((message, index) => (
              <div
                key={index}
                className={cn(
                  "border-line rounded-lg border px-4 py-3",
                  message.from === "you" ? "bg-surface-sunken ml-7" : "bg-surface mr-7",
                )}
              >
                <p className="text-ink-muted mb-1 text-xs font-semibold">
                  {message.from === "you" ? "You" : "Studio assistant"}
                </p>
                <p className="text-ink leading-relaxed break-words whitespace-pre-wrap">{message.text}</p>
              </div>
            ))}
          </div>

          {proposal ? (
            <section
              aria-label="Proposed changes"
              className="border-line bg-surface mt-4 overflow-hidden rounded-lg border"
            >
              <div className="border-line border-b px-4 py-3">
                <h3 ref={reviewHeading} tabIndex={-1} className="flex items-center gap-2 font-semibold">
                  <PencilLine aria-hidden className="text-burgundy size-4" />
                  Review changes
                </h3>
                <p className="text-ink-soft mt-1 break-words">{proposal.summary}</p>
              </div>
              <dl className="divide-line divide-y">
                {proposal.changes.map(({ field, before, after }, index) => (
                  <div key={index} className="space-y-1.5 px-4 py-3">
                    <dt className="text-ink font-medium break-words">{field.replaceAll("_", " ")}</dt>
                    <dd className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-start gap-2">
                      <span className="text-ink-muted min-w-0 break-words whitespace-pre-wrap">
                        <span className="mb-1 block text-xs font-semibold">Before</span>
                        {before || "Empty"}
                      </span>
                      <ArrowRight aria-hidden className="text-ink-muted mt-1 size-4" />
                      <span className="text-ink min-w-0 break-words whitespace-pre-wrap">
                        <span className="text-burgundy mb-1 block text-xs font-semibold">After</span>
                        {after || "Empty"}
                      </span>
                    </dd>
                  </div>
                ))}
              </dl>
              <div className="border-line flex flex-wrap justify-end gap-2 border-t px-4 py-3">
                <Button type="button" variant="ghost" size="sm" disabled={pending !== null} onClick={discard}>
                  Discard
                </Button>
                <Button type="button" size="sm" disabled={pending !== null} onClick={() => void apply()}>
                  {pending === "apply" ? "Applying…" : "Apply changes"}
                </Button>
              </div>
            </section>
          ) : null}

          {pending === "chat" ? (
            <p role="status" className="text-ink-soft mt-4">
              Getting an answer…
            </p>
          ) : null}
          {error ? (
            <p role="alert" className="border-destructive/40 text-destructive mt-4 rounded-lg border p-3">
              {error}
            </p>
          ) : null}
        </div>

        <form onSubmit={ask} className="border-line bg-surface flex items-end gap-2 border-t p-4">
          <label htmlFor={questionId} className="sr-only">
            Ask the studio assistant
          </label>
          <Textarea
            ref={input}
            id={questionId}
            className="max-h-32 min-h-12 resize-none"
            rows={2}
            value={draft}
            maxLength={2000}
            disabled={pending !== null || proposal !== null}
            onChange={(event) => setDraft(event.target.value)}
            placeholder={
              proposal ? "Review the proposed changes first" : "Ask a question or request a change"
            }
          />
          <Button
            type="submit"
            size="icon"
            aria-label="Send question"
            disabled={!draft.trim() || pending !== null || proposal !== null}
          >
            <ArrowUp aria-hidden className="size-4" />
          </Button>
        </form>
      </SheetContent>
    </Sheet>
  );
}
