"use client";

import { Dialog as DialogPrimitive } from "@base-ui/react/dialog";
import { useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  ArrowUp,
  CalendarDays,
  ListTodo,
  MessageCircle,
  Mic,
  Minus,
  PencilLine,
  Sparkles,
  Square,
  UserPlus,
  Users,
} from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogDescription,
  DialogPortal,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";
import { cn } from "@/lib/utils";

import { AssistantReply } from "./assistant-reply";
import { VoiceWaveform } from "./voice-waveform";
import { useVoiceInput, type VoiceLanguage } from "./voice-input";

type Message = { from: "you" | "assistant"; text: string };
type Proposal = components["schemas"]["Proposal"];

const LANGUAGES = {
  auto: "Match question",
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
const VOICE_LANGUAGES = [
  "auto",
  "en",
  "hi",
  "hi-to-en",
  "ta",
  "te",
  "kn",
  "ml",
] as const satisfies readonly VoiceLanguage[];

const SUGGESTIONS = [
  { title: "Upcoming bookings", prompt: "What bookings are coming up?", icon: CalendarDays },
  { title: "Open tasks", prompt: "Which studio tasks are still open?", icon: ListTodo },
  { title: "Recent leads", prompt: "Show me recent leads.", icon: Users },
  { title: "Add a client", prompt: "Add a client named ", icon: UserPlus },
];

export function StudioAssistant() {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [language, setLanguage] = useState<ResponseLanguage>("auto");
  const [voiceLanguage, setVoiceLanguage] = useState<VoiceLanguage>("auto");
  const [messages, setMessages] = useState<Message[]>([]);
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [pending, setPending] = useState<"chat" | "apply" | null>(null);
  const [error, setError] = useState("");
  const list = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const reviewHeading = useRef<HTMLHeadingElement>(null);
  const questionId = useId();
  const languageId = useId();
  const voiceLanguageId = useId();
  const request = useRef<AbortController | null>(null);
  const queries = useQueryClient();
  const voice = useVoiceInput((text) => {
    const next = [draft.trimEnd(), text].filter(Boolean).join(" ");
    if (next.length > 2000) {
      setError("The transcript is too long for this draft. Try a shorter recording.");
      return;
    }
    setDraft(next);
  }, setError);

  useEffect(() => {
    const element = list.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [messages, open, pending, proposal, error]);

  useEffect(() => {
    if (open && proposal && !pending) reviewHeading.current?.focus();
  }, [open, pending, proposal]);

  useEffect(() => () => request.current?.abort(), []);

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = draft.trim();
    if (!message || request.current || proposal || voice.state) return;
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
      if (request.current === controller) {
        request.current = null;
        if (!controller.signal.aborted) setPending(null);
      }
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
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) voice.cancel();
        setOpen(next);
      }}
      modal={false}
    >
      <DialogTrigger
        render={
          <Button
            type="button"
            size="icon"
            aria-label="Studio assistant"
            data-slot="assistant-launcher"
            className="shadow-overlay fixed right-4 bottom-[max(1rem,env(safe-area-inset-bottom))] z-40 size-14 rounded-full sm:right-6"
          />
        }
      >
        {open ? <Minus aria-hidden className="size-6" /> : <MessageCircle aria-hidden className="size-6" />}
      </DialogTrigger>

      <DialogPortal>
        <DialogPrimitive.Popup
          data-slot="assistant-panel"
          className="border-line bg-paper text-ink shadow-overlay fixed right-4 bottom-[calc(max(1rem,env(safe-area-inset-bottom))+4.25rem)] z-50 flex h-[min(36rem,calc(100dvh-6rem-env(safe-area-inset-bottom)))] w-[min(27rem,calc(100%-2rem))] origin-bottom flex-col overflow-hidden rounded-2xl border outline-none data-ending-style:scale-95 data-ending-style:opacity-0 data-starting-style:scale-95 data-starting-style:opacity-0 motion-safe:transition-[scale,opacity] motion-safe:duration-150 sm:right-6"
          initialFocus={proposal ? reviewHeading : undefined}
        >
          <header className="border-line bg-surface shrink-0 border-b pb-3">
            <div className="bg-oxblood text-paper flex items-center gap-3 px-4 py-2.5">
              <span className="bg-champagne-subtle text-burgundy grid size-9 shrink-0 place-items-center rounded-full">
                <Sparkles aria-hidden className="size-4" />
              </span>
              <DialogTitle className="text-paper flex-1 text-base leading-tight font-bold">
                Studio assistant
              </DialogTitle>
              <DialogClose
                render={
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="text-inherit hover:bg-white/15 hover:text-inherit"
                    aria-label="Minimize chat"
                  />
                }
              >
                <Minus aria-hidden className="size-5" />
              </DialogClose>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-3 px-4">
              <div className="min-w-0 space-y-1">
                <label htmlFor={languageId} className="text-ink-soft text-xs font-medium">
                  Reply in
                </label>
                <NativeSelect
                  id={languageId}
                  value={language}
                  disabled={pending !== null || proposal !== null}
                  onChange={(event) => setLanguage(event.target.value as ResponseLanguage)}
                  className="bg-paper focus-visible:ring-ring pr-7 pl-2 text-xs focus-visible:ring-2"
                >
                  {Object.entries(LANGUAGES).map(([value, name]) => (
                    <option key={value} value={value}>
                      {name}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <div className="min-w-0 space-y-1">
                <label htmlFor={voiceLanguageId} className="text-ink-soft text-xs font-medium">
                  Spoken language
                </label>
                <NativeSelect
                  id={voiceLanguageId}
                  value={voiceLanguage}
                  disabled={voice.state !== null}
                  onChange={(event) => setVoiceLanguage(event.target.value as VoiceLanguage)}
                  className="bg-paper focus-visible:ring-ring pr-7 pl-2 text-xs focus-visible:ring-2"
                >
                  {VOICE_LANGUAGES.map((value) => (
                    <option value={value} key={value}>
                      {value === "auto"
                        ? "Auto-detect"
                        : value === "hi"
                          ? "हिन्दी / Hinglish"
                          : value === "hi-to-en"
                            ? "Hindi to English"
                            : LANGUAGES[value]}
                    </option>
                  ))}
                </NativeSelect>
              </div>
            </div>
          </header>

          <div ref={list} className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 py-4">
            <DialogDescription className="sr-only">
              Ask about studio bookings, tasks, leads or clients.
            </DialogDescription>
            {messages.length === 0 && pending !== "chat" ? (
              <div className="space-y-4">
                <div>
                  <h3 className="text-lg font-semibold tracking-tight text-balance">How can I help?</h3>
                  <p className="text-ink-soft mt-1 text-sm">Choose a prompt to edit before sending.</p>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  {SUGGESTIONS.map(({ title, prompt, icon: Icon }) => (
                    <Button
                      key={title}
                      type="button"
                      variant="outline"
                      className="border-line h-auto min-h-14 w-full justify-start gap-2 rounded-xl px-2.5 py-2 text-left whitespace-normal"
                      disabled={Boolean(draft.trim()) || pending !== null || voice.state !== null}
                      onClick={() => {
                        setDraft(prompt);
                        input.current?.focus();
                      }}
                    >
                      <Icon aria-hidden className="text-burgundy size-4" />
                      <span>{title}</span>
                    </Button>
                  ))}
                </div>
              </div>
            ) : null}

            <div role="log" aria-label="Assistant conversation" className="flex flex-col gap-2.5">
              {(pending === "chat" ? [...messages, { from: "you", text: draft.trim() }] : messages).map(
                (message, index) => (
                  <div
                    key={index}
                    className={cn(
                      "max-w-[92%] min-w-0 rounded-2xl px-3 py-2 text-sm",
                      message.from === "you"
                        ? "bg-oxblood text-paper self-end rounded-br-sm"
                        : "border-line bg-surface w-fit self-start rounded-bl-sm border",
                    )}
                  >
                    <p className="sr-only">{message.from === "you" ? "You" : "Studio assistant"}</p>
                    {message.from === "assistant" ? (
                      <AssistantReply text={message.text} />
                    ) : (
                      <p dir="auto" className="leading-relaxed wrap-break-word whitespace-pre-wrap">
                        {message.text}
                      </p>
                    )}
                  </div>
                ),
              )}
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
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={pending !== null}
                    onClick={discard}
                  >
                    Discard
                  </Button>
                  <Button type="button" size="sm" disabled={pending !== null} onClick={() => void apply()}>
                    {pending === "apply" ? "Applying…" : "Apply changes"}
                  </Button>
                </div>
              </section>
            ) : null}

            {pending === "chat" ? (
              <p
                role="status"
                className="border-line bg-surface text-ink-soft mt-3 inline-block rounded-2xl rounded-bl-sm border px-3 py-2 text-sm"
              >
                Getting an answer…
              </p>
            ) : null}
            {error ? (
              <p role="alert" className="border-destructive/40 text-destructive mt-4 rounded-lg border p-3">
                {error}
              </p>
            ) : null}
          </div>

          <form onSubmit={ask} className="border-line bg-surface shrink-0 space-y-2 border-t p-3">
            {voice.state ? (
              <p role="status" className="text-ink-soft flex min-h-6 items-center gap-2 px-1 text-xs">
                {voice.state === "recording"
                  ? "Listening… up to 30 seconds"
                  : voice.state === "starting"
                    ? "Waiting for microphone…"
                    : voiceLanguage === "hi-to-en"
                      ? "Translating to English…"
                      : "Transcribing your recording…"}
                {voice.state === "recording" && <VoiceWaveform stream={voice.stream} />}
              </p>
            ) : null}
            <div className="border-line bg-paper focus-within:border-ring/60 flex items-end gap-1.5 rounded-2xl border p-1.5">
              <label htmlFor={questionId} className="sr-only">
                Ask the studio assistant
              </label>
              <Textarea
                ref={input}
                id={questionId}
                dir="auto"
                className="max-h-32 min-h-11 resize-none border-transparent bg-transparent px-2 shadow-none focus-visible:border-transparent focus-visible:ring-0"
                rows={2}
                value={draft}
                maxLength={2000}
                disabled={pending !== null || proposal !== null || voice.state !== null}
                onChange={(event) => setDraft(event.target.value)}
                placeholder={
                  proposal ? "Review the proposed changes first" : "Ask a question or request a change"
                }
              />
              <Button
                type="button"
                size="icon"
                variant={voice.state === "recording" ? "destructive" : "ghost"}
                className="size-11 rounded-xl"
                aria-label={voice.state === "recording" ? "Stop recording" : "Record voice question"}
                disabled={
                  pending !== null ||
                  proposal !== null ||
                  voice.state === "starting" ||
                  voice.state === "transcribing"
                }
                onClick={voice.state === "recording" ? voice.stop : () => void voice.start(voiceLanguage)}
              >
                {voice.state === "recording" ? (
                  <Square aria-hidden className="size-4" />
                ) : (
                  <Mic aria-hidden className="size-4" />
                )}
              </Button>
              <Button
                type="submit"
                size="icon"
                className="size-11 rounded-xl"
                aria-label="Send question"
                disabled={!draft.trim() || pending !== null || proposal !== null || voice.state !== null}
              >
                <ArrowUp aria-hidden className="size-4" />
              </Button>
            </div>
          </form>
        </DialogPrimitive.Popup>
      </DialogPortal>
    </Dialog>
  );
}
