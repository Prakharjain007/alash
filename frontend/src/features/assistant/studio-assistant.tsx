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
  Paperclip,
} from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { AiFillButton } from "@/components/shared/ai-fill";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogDescription,
  DialogPortal,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";
import { cn } from "@/lib/utils";

import { AssistantReply } from "./assistant-reply";
import { streamChat } from "./chat-stream";
import { VoiceWaveform } from "./voice-waveform";
import { useVoiceInput, type VoiceLanguage } from "./voice-input";

type Message = {
  from: "you" | "assistant";
  text: string;
  links?: components["schemas"]["ChatResponse"]["links"];
  suggestions?: string[];
  choices?: components["schemas"]["ChatResponse"]["choices"];
};
type AttachmentKind = "client" | "expense" | "services";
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

// Complete questions send on tap; prompts ending in a space need the rest typed first.
const SUGGESTIONS = [
  { title: "Upcoming bookings", prompt: "What bookings are coming up?", icon: CalendarDays },
  { title: "Open tasks", prompt: "Which studio tasks are still open?", icon: ListTodo },
  { title: "Recent leads", prompt: "Show me recent leads.", icon: Users },
  { title: "Add a client", prompt: "Add a client named ", icon: UserPlus },
  { title: "Add an enquiry", prompt: "Create a lead for ", icon: UserPlus },
  { title: "Overdue balances", prompt: "Show overdue balances", icon: ListTodo },
  { title: "Pending deliveries", prompt: "Show pending deliverables", icon: ListTodo },
];

export function StudioAssistant() {
  const [open, setOpen] = useState(false);
  const [attachmentKind, setAttachmentKind] = useState<AttachmentKind | "">("");
  const [serviceOptions, setServiceOptions] = useState<
    NonNullable<components["schemas"]["Extraction"]["services"]>["services"]
  >([]);
  const [draft, setDraft] = useState("");
  const [language, setLanguage] = useState<ResponseLanguage>("auto");
  const [voiceLanguage, setVoiceLanguage] = useState<VoiceLanguage>("auto");
  const [messages, setMessages] = useState<Message[]>([]);
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [pending, setPending] = useState<"chat" | "apply" | null>(null);
  // The answer as it is being written; replaced by the full reply when it arrives.
  const [partial, setPartial] = useState("");
  const [error, setError] = useState("");
  const [retry, setRetry] = useState<string | null>(null);
  const refocus = useRef(false);
  const undoSend = useRef<(() => void) | null>(null);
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
  }, [messages, open, pending, proposal, error, partial]);

  useEffect(() => {
    if (open && proposal && !pending) reviewHeading.current?.focus();
  }, [open, pending, proposal]);

  useEffect(() => () => request.current?.abort(), []);

  useEffect(() => {
    if (pending || proposal || !refocus.current) return;
    refocus.current = false;
    input.current?.focus();
  }, [pending, proposal]);

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    void call(api.GET("/api/v1/assistant/history", { signal: controller.signal }))
      .then((history) => {
        if (controller.signal.aborted) return;
        setMessages((previous) =>
          previous.length
            ? previous
            : history.flatMap(({ question, answer }): Message[] => [
                { from: "you", text: question },
                { from: "assistant", text: answer },
              ]),
        );
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Could not load previous messages.");
      });
    return () => controller.abort();
  }, [open]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || request.current || proposal || voice.state) return;
    const controller = new AbortController();
    request.current = controller;
    refocus.current = document.activeElement === input.current;
    const question: Message = { from: "you", text: message };
    // Show the question at once and free the composer while the answer loads.
    setMessages((previous) => [...previous, question]);
    setDraft((current) => (current.trim() === message ? "" : current));
    setError("");
    setRetry(null);
    setPartial("");
    setPending("chat");
    const restore = () => {
      setMessages((previous) => previous.filter((entry) => entry !== question));
      setDraft((current) => current || message);
    };
    undoSend.current = restore;
    try {
      const result = await streamChat({ message, language }, controller.signal, (text) => {
        if (!controller.signal.aborted) setPartial((current) => current + text);
      });
      if (controller.signal.aborted) return;
      setPartial("");
      setMessages((previous) => [
        ...previous,
        {
          from: "assistant",
          text: result.answer,
          links: result.links,
          suggestions: result.suggestions,
          choices: result.choices,
        },
      ]);
      setProposal(result.proposal ?? null);
    } catch (failure) {
      if (controller.signal.aborted) return;
      setPartial("");
      restore();
      setError(chatError(failure));
      if (
        !(failure instanceof ApiError) ||
        failure.status === 0 ||
        failure.status === 429 ||
        failure.status >= 500
      ) {
        setRetry(message);
      }
    } finally {
      if (request.current === controller) {
        request.current = null;
        undoSend.current = null;
        if (!controller.signal.aborted) setPending(null);
      }
    }
  }

  function stop() {
    if (pending !== "chat" || !request.current) return;
    request.current.abort();
    request.current = null;
    setPartial("");
    undoSend.current?.();
    undoSend.current = null;
    refocus.current = true;
    setPending(null);
  }

  function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void send(draft);
  }

  function submitOnEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    event.currentTarget.form?.requestSubmit();
  }

  async function apply() {
    if (!proposal || request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setError("");
    setRetry(null);
    setPending("apply");
    try {
      const result = await call(
        api.POST("/api/v1/assistant/apply", {
          body: { token: proposal.token },
          signal: controller.signal,
        }),
      );
      if (controller.signal.aborted) return;
      setMessages((previous) => [
        ...previous,
        { from: "assistant", text: result.answer, links: result.links },
      ]);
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
    setRetry(null);
  }

  function applyExtracted(extracted: components["schemas"]["Extraction"]) {
    if (extracted.services?.services.length) {
      setServiceOptions(extracted.services.services);
      return;
    }
    const data = extracted.client ?? extracted.expense;
    if (!data) return;
    const fields = Object.entries(data)
      .filter(([, value]) => value != null && value !== "")
      .map(([key, value]) => `${key.replaceAll("_", " ")}: ${value}`)
      .join("\n");
    const heading = extracted.client
      ? "Create a lead using these reviewed details."
      : "Record an order expense using these reviewed details. Booking: ";
    setDraft((current) => [current, heading, fields].filter(Boolean).join("\n").slice(0, 2000));
    input.current?.focus();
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
          className="border-line bg-paper text-ink shadow-overlay fixed right-4 bottom-[calc(max(1rem,env(safe-area-inset-bottom))+4.25rem)] z-50 flex h-[min(36rem,calc(100dvh-6rem-env(safe-area-inset-bottom)))] w-[min(27rem,calc(100%-2rem))] origin-bottom flex-col overflow-hidden rounded-2xl border outline-none data-ending-style:scale-95 data-ending-style:opacity-0 data-starting-style:scale-95 data-starting-style:opacity-0 motion-safe:transition-[scale,opacity] motion-safe:duration-150 max-sm:inset-x-2 max-sm:w-auto sm:right-6"
          initialFocus={proposal ? reviewHeading : undefined}
        >
          <header className="border-line bg-surface shrink-0 border-b pb-3">
            <div className="bg-oxblood text-paper flex items-center gap-3 px-4 py-2.5">
              <span className="bg-champagne-subtle text-burgundy grid size-9 shrink-0 place-items-center rounded-full">
                <Sparkles aria-hidden className="size-4" />
              </span>
              <DialogTitle className="text-paper flex-1">Studio assistant</DialogTitle>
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
                  <h3 className="text-subsection font-semibold text-balance">How can I help?</h3>
                  <p className="text-ink-soft mt-1 text-sm">
                    Tap a question to ask it, or pick a request and finish typing it.
                  </p>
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
                        if (!prompt.endsWith(" ")) {
                          void send(prompt);
                          return;
                        }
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
              {messages.map((message, index) => (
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
                    <>
                      <AssistantReply text={message.text} />
                      {message.links?.map(({ url, label }) => {
                        if (!(
                          (url.startsWith("/") && !url.startsWith("//")) ||
                          url.startsWith("https://wa.me/")
                        ))
                          return null;
                        return (
                          <a
                            key={url}
                            href={url}
                            target={url.startsWith("https:") ? "_blank" : undefined}
                            rel="noopener noreferrer"
                            className="text-burgundy mt-2 block font-medium underline"
                          >
                            {label}
                          </a>
                        );
                      })}
                      {message.choices?.map(({ label, proposal: choice }) => (
                        <Button
                          key={choice.token}
                          type="button"
                          variant="outline"
                          size="sm"
                          className="mt-2"
                          disabled={Boolean(pending || proposal || voice.state)}
                          onClick={() => {
                            setProposal(choice);
                            setMessages((current) =>
                              current.map((entry) => (entry === message ? { ...entry, choices: [] } : entry)),
                            );
                          }}
                        >
                          {label}
                        </Button>
                      ))}
                      {message.suggestions?.map((suggestion) => (
                        <Button
                          key={suggestion}
                          type="button"
                          variant="outline"
                          size="sm"
                          className="me-2 mt-2"
                          disabled={Boolean(draft.trim() || pending || proposal || voice.state)}
                          onClick={() => {
                            setDraft(suggestion);
                            input.current?.focus();
                          }}
                        >
                          {suggestion}
                        </Button>
                      ))}
                    </>
                  ) : (
                    <p dir="auto" className="leading-relaxed wrap-break-word whitespace-pre-wrap">
                      {message.text}
                    </p>
                  )}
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
                  <p className="text-ink-muted text-caption mt-1">
                    Nothing is saved until you press Apply changes.
                  </p>
                </div>
                <dl className="divide-line divide-y">
                  {proposal.changes.map(({ field, before, after }, index) => (
                    <div key={index} className="space-y-1.5 px-4 py-3">
                      <dt className="text-ink font-medium break-words first-letter:uppercase">
                        {field.replaceAll("_", " ")}
                      </dt>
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

            {pending === "chat" && partial ? (
              <div
                aria-busy="true"
                className="border-line bg-surface mt-2.5 w-fit max-w-[92%] min-w-0 rounded-2xl rounded-bl-sm border px-3 py-2 text-sm"
              >
                <p className="sr-only">Studio assistant is writing</p>
                <AssistantReply text={partial} />
              </div>
            ) : pending === "chat" ? (
              <p
                role="status"
                className="border-line bg-surface text-ink-soft mt-3 inline-block rounded-2xl rounded-bl-sm border px-3 py-2 text-sm"
              >
                Getting an answer…
              </p>
            ) : null}
            {error ? (
              <div
                role="alert"
                className="border-destructive/40 text-destructive mt-4 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-lg border p-3"
              >
                <p className="min-w-0 flex-1">{error}</p>
                {retry ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={pending !== null || voice.state !== null}
                    onClick={() => void send(retry)}
                  >
                    Try again
                  </Button>
                ) : null}
              </div>
            ) : null}
          </div>

          <form onSubmit={ask} className="border-line bg-surface shrink-0 space-y-2 border-t p-3">
            {!pending && !proposal && !voice.state ? (
              <>
                {attachmentKind ? (
                  <AiFillButton
                    key={attachmentKind}
                    kind={attachmentKind}
                    submitLabel="Extract details"
                    open
                    onOpenChange={(open) => !open && setAttachmentKind("")}
                    onDraft={(extracted) => {
                      setAttachmentKind("");
                      applyExtracted(extracted);
                    }}
                  />
                ) : null}
                {serviceOptions.length > 0 ? (
                  <div className="max-h-24 overflow-y-auto" aria-label="Extracted services">
                    {serviceOptions.map((line, index) => (
                      <Button
                        key={index}
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          const price = line.price_rupees == null ? "" : ` for ₹${line.price_rupees}`;
                          const unit = line.unit ? ` ${line.unit}` : "";
                          setDraft((current) =>
                            [current, `Create a ${line.kind ?? "service"} named ${line.name}${price}${unit}`]
                              .filter(Boolean)
                              .join("\n")
                              .slice(0, 2000),
                          );
                          setServiceOptions([]);
                          input.current?.focus();
                        }}
                      >
                        {line.name}
                      </Button>
                    ))}
                  </div>
                ) : null}
              </>
            ) : null}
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
            <div className="border-line bg-paper focus-within:border-ring/60 flex items-center gap-1 rounded-2xl border p-1.5">
              <DropdownMenu>
                <DropdownMenuTrigger
                  disabled={pending !== null || proposal !== null || voice.state !== null}
                  render={
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      className="text-ink-soft size-10 shrink-0 rounded-xl sm:size-11"
                      aria-label="Attach a photo"
                    />
                  }
                >
                  <Paperclip aria-hidden className="size-4" />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="start" side="top" className="w-auto min-w-48">
                  <DropdownMenuItem onClick={() => setAttachmentKind("client")}>
                    Customer message
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => setAttachmentKind("expense")}>
                    Bill or receipt
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => setAttachmentKind("services")}>Rate card</DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
              <label htmlFor={questionId} className="sr-only">
                Ask the studio assistant
              </label>
              <Textarea
                ref={input}
                id={questionId}
                dir="auto"
                className="max-h-32 min-h-10 min-w-0 flex-1 resize-none border-transparent bg-transparent px-1 py-2 text-sm leading-6 shadow-none placeholder:truncate focus-visible:border-transparent focus-visible:ring-0 sm:min-h-11 sm:py-2.5"
                rows={1}
                value={draft}
                maxLength={2000}
                disabled={pending === "apply" || proposal !== null || voice.state !== null}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={submitOnEnter}
                enterKeyHint="send"
                placeholder={proposal ? "Review the changes first" : "Ask or request a change"}
              />
              <Button
                type="button"
                size="icon"
                variant={voice.state === "recording" ? "destructive" : "ghost"}
                className="size-10 shrink-0 rounded-xl sm:size-11"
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
              {pending === "chat" ? (
                <Button
                  type="button"
                  size="icon"
                  variant="outline"
                  className="size-10 shrink-0 rounded-xl sm:size-11"
                  aria-label="Stop answer"
                  onClick={stop}
                >
                  <Square aria-hidden className="size-4" />
                </Button>
              ) : (
                <Button
                  type="submit"
                  size="icon"
                  className="size-10 shrink-0 rounded-xl sm:size-11"
                  aria-label="Send question"
                  disabled={!draft.trim() || pending !== null || proposal !== null || voice.state !== null}
                >
                  <ArrowUp aria-hidden className="size-4" />
                </Button>
              )}
            </div>
          </form>
        </DialogPrimitive.Popup>
      </DialogPortal>
    </Dialog>
  );
}

function chatError(failure: unknown) {
  if (!(failure instanceof ApiError)) return "Couldn’t get an answer. Try again.";
  if (failure.code === "rate_limited")
    return "That’s a lot of questions at once. Wait a minute, then try again.";
  return failure.message;
}
