"use client";

import { Dialog as DialogPrimitive } from "@base-ui/react/dialog";
import { useQueryClient } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowRight,
  ArrowLeft,
  ArrowUpRight,
  ArrowUp,
  CalendarDays,
  History,
  Languages,
  ListTodo,
  MessageCircle,
  Mic,
  Minus,
  PencilLine,
  RotateCcw,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Square,
  UserPlus,
  Users,
  Paperclip,
  Search,
  X,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { AiFillButton } from "@/components/shared/ai-fill";
import { imageBase64 } from "@/components/shared/proof-picker";
import { Button, buttonVariants } from "@/components/ui/button";
import { CopyMorphIcon } from "@/components/shared/copy-button";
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
import { AiCreditsMeter, aiCreditsKey } from "@/features/subscription/ai-credits";
import { ApiError, call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";
import { showError } from "@/lib/notify";
import { cn } from "@/lib/utils";

import { AssistantReply } from "./assistant-reply";
import { AssistantChats } from "./assistant-chats";
import { streamChat } from "./chat-stream";
import { assistantEntryForPath, type AssistantRecord } from "./entry";
import { VoiceWaveform } from "./voice-waveform";
import { useVoiceInput, type VoiceLanguage } from "./voice-input";
import { useAssistantSettings } from "./assistant-settings";

type Message = {
  from: "you" | "assistant";
  text: string;
  links?: components["schemas"]["ChatResponse"]["links"];
  suggestions?: string[];
  choices?: components["schemas"]["ChatResponse"]["choices"];
  actionId?: string | null;
  exchangeId?: string | null;
  feedback?: "helpful" | "unhelpful" | null;
  actions?: Action[];
  route?: components["schemas"]["ChatResponse"]["route"];
  chart?: components["schemas"]["ChatChart"] | null;
};
type AttachmentKind = "client" | "expense" | "services";
type Proposal = components["schemas"]["Proposal"];
type Action = components["schemas"]["ActionOut"];

function ReplyChart({ chart }: { chart: components["schemas"]["ChatChart"] }) {
  const maximum = Math.max(1, ...chart.points.map(({ value }) => Math.abs(value)));
  return (
    <figure className="border-line bg-surface mt-3 space-y-2 rounded-lg border p-3">
      <figcaption className="text-sm font-semibold">{chart.title}</figcaption>
      <ul className="space-y-2">
        {chart.points.map(({ label, value, display }) => (
          <li key={label} className="space-y-1">
            <div className="flex justify-between gap-4 text-xs">
              <span>{label}</span>
              <span className="tabular-nums">{display}</span>
            </div>
            <div aria-hidden className="bg-surface-sunken h-1.5 overflow-hidden rounded-full">
              <div
                className="bg-burgundy h-full rounded-full"
                style={{ width: `${(Math.abs(value) / maximum) * 100}%` }}
              />
            </div>
          </li>
        ))}
      </ul>
    </figure>
  );
}

function historyMessages(history: components["schemas"]["ExchangeOut"][]): Message[] {
  return history.flatMap(({ id, question, answer, actions, feedback, links, route }) => [
    { from: "you", text: question },
    { from: "assistant", text: answer, actions, feedback, exchangeId: id, links, route },
  ]);
}

function ReplyLinks({
  links,
  sources,
  onFollowUp,
}: {
  links: Message["links"];
  sources: boolean;
  onFollowUp?: (label: string, url: string) => void;
}) {
  const safeLinks = links?.filter(
    ({ url }) => (/^\/(?![\\/])/.test(url) && !/[\\\s]/.test(url)) || url.startsWith("https://wa.me/"),
  );
  if (!safeLinks?.length) return null;
  const records = sources ? safeLinks.filter(({ url }) => url.startsWith("/")) : [];
  return (
    <div className="border-line mt-3 space-y-2 border-t pt-2.5">
      <p className="text-ink-muted text-xs font-semibold">{sources ? "Sources" : "Related links"}</p>
      <ul className="flex flex-wrap gap-1.5">
        {safeLinks.map(({ url, label }) => (
          <li key={`${url}:${label}`} className="max-w-full min-w-0">
            <a
              href={url}
              target={url.startsWith("https:") ? "_blank" : undefined}
              rel="noopener noreferrer"
              className="border-line bg-paper text-burgundy hover:bg-champagne-subtle inline-flex max-w-full items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium wrap-break-word"
            >
              {label}
              <ArrowUpRight aria-hidden className="size-3 shrink-0" />
            </a>
          </li>
        ))}
      </ul>
      {records.length > 0 && (
        <DropdownMenu>
          <DropdownMenuTrigger
            disabled={!onFollowUp}
            render={<Button type="button" variant="ghost" size="sm" className="text-burgundy" />}
          >
            <MessageCircle aria-hidden className="size-4" />
            Ask about a source
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start">
            {records.map(({ url, label }) => (
              <DropdownMenuItem key={`${url}:${label}`} onClick={() => onFollowUp?.(label, url)}>
                {label}
              </DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
      )}
    </div>
  );
}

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
  { title: "Plan a booking", prompt: "Create a booking for ", icon: CalendarDays },
];

export function StudioAssistant({
  fullPage = false,
  initialEntry,
  identity,
}: {
  fullPage?: boolean;
  identity?: string;
  initialEntry?: { prompt: string; record?: AssistantRecord };
}) {
  const [open, setOpen] = useState(false);
  const visible = fullPage || open;
  const [attachmentKind, setAttachmentKind] = useState<AttachmentKind | "">("");
  // A payment screenshot or photo: sent once for the assistant to read, then attached to the payment
  // it records when the proposal is applied.
  const [paymentImage, setPaymentImage] = useState<string | null>(null);
  const proofForApply = useRef<string | null>(null);
  const paymentFiles = useRef<HTMLInputElement>(null);
  const paymentCamera = useRef<HTMLInputElement>(null);
  const [serviceOptions, setServiceOptions] = useState<
    NonNullable<components["schemas"]["Extraction"]["services"]>["services"]
  >([]);
  const [draft, setDraft] = useState(initialEntry?.prompt ?? "");
  const [record, setRecord] = useState(initialEntry?.record);
  const [findOpen, setFindOpen] = useState(false);
  const [showChats, setShowChats] = useState(false);
  const [threadId, setThreadId] = useState<string>();
  const [rating, setRating] = useState<string>();
  const [findText, setFindText] = useState("");
  const settings = useAssistantSettings(identity, visible);
  const [localLanguage, setLanguage] = useState<ResponseLanguage>("auto");
  const language = identity ? settings.value.reply_language : localLanguage;
  const [showLanguages, setShowLanguages] = useState(false);
  const [localVoiceLanguage, setVoiceLanguage] = useState<VoiceLanguage>("auto");
  const voiceLanguage = identity ? settings.value.speech_language : localVoiceLanguage;
  const [documentPreview, setDocumentPreview] = useState<components["schemas"]["DocumentPreview"]>();
  const [readingDocument, setReadingDocument] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const upload = useRef<AbortController | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [actionId, setActionId] = useState<string | null>(null);
  const [confirmClear, setConfirmClear] = useState(false);
  const [managing, setManaging] = useState(false);
  const [pending, setPending] = useState<"chat" | "apply" | null>(null);
  // The answer as it is being written; replaced by the full reply when it arrives.
  const [partial, setPartial] = useState("");
  const [slow, setSlow] = useState(false);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState<string | null>(null);
  const [showLatest, setShowLatest] = useState(false);
  const [copyResult, setCopyResult] = useState<{ message: Message; success: boolean } | null>(null);
  const followLatest = useRef(true);
  const refocus = useRef(false);
  const undoSend = useRef<(() => void) | null>(null);
  const list = useRef<HTMLDivElement>(null);
  const findInput = useRef<HTMLInputElement>(null);
  const page = useRef<HTMLElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const reviewHeading = useRef<HTMLHeadingElement>(null);
  const questionId = useId();
  const languageId = useId();
  const languageControlsId = useId();
  const findInputId = useId();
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
    if (element && followLatest.current) element.scrollTop = element.scrollHeight;
  }, [messages, visible, pending, proposal, error, partial]);

  useEffect(() => {
    if (findOpen && visible) findInput.current?.focus();
  }, [findOpen, visible]);

  const findQuery = findText.trim().toLocaleLowerCase();
  const findMatches = findQuery
    ? messages.flatMap(({ text, from }, index) => {
        const match = text.toLocaleLowerCase().indexOf(findQuery);
        if (match < 0) return [];
        const start = Math.max(match - 38, 0);
        const snippet = text.slice(start, start + 135).replace(/\s+/g, " ");
        return [{ index, from, snippet: `${start ? "…" : ""}${snippet}` }];
      })
    : [];

  function goToMatch(index: number) {
    const area = list.current;
    const item = area?.querySelector<HTMLElement>(`[data-message-index="${index}"]`);
    if (!area || !item) return;
    followLatest.current = false;
    setShowLatest(true);
    area.scrollTop += item.getBoundingClientRect().top - area.getBoundingClientRect().top - 12;
    item.focus({ preventScroll: true });
  }

  useEffect(() => {
    const viewport = window.visualViewport;
    const surface = page.current;
    if (!fullPage || !viewport || !surface) return;

    function fitViewport() {
      if (!viewport || !surface) return;
      if (viewport.scale === 1) {
        surface.style.setProperty("--assistant-viewport-height", `${viewport.height}px`);
      } else {
        surface.style.removeProperty("--assistant-viewport-height");
      }
      if (list.current && followLatest.current) list.current.scrollTop = list.current.scrollHeight;
    }

    fitViewport();
    viewport.addEventListener("resize", fitViewport);
    return () => viewport.removeEventListener("resize", fitViewport);
  }, [fullPage]);

  function jumpToLatest() {
    followLatest.current = true;
    setShowLatest(false);
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }

  function selectThread(id?: string) {
    if (request.current) return;
    setShowChats(false);
    if (id === threadId) return;
    upload.current?.abort();
    upload.current = null;
    setReadingDocument(false);
    setDocumentPreview(undefined);
    setPaymentImage(null);
    setThreadId(id);
    setMessages([]);
    setProposal(null);
    setActionId(null);
    setDraft("");
    setRecord(undefined);
    setPartial("");
    setRetry(null);
    setError("");
    jumpToLatest();
  }

  async function rateReply(message: Message, value: "helpful" | "unhelpful") {
    if (!message.exchangeId || rating) return;
    const exchangeId = message.exchangeId;
    setRating(exchangeId);
    setError("");
    const next = message.feedback === value ? null : value;
    try {
      await call(
        api.PUT("/api/v1/assistant/history/{exchange_id}/feedback", {
          params: { path: { exchange_id: exchangeId } },
          body: { value: next },
        }),
      );
      setMessages((history) =>
        history.map((entry) => (entry.exchangeId === exchangeId ? { ...entry, feedback: next } : entry)),
      );
    } catch {
      setError("Couldn’t save feedback. Try again.");
    } finally {
      setRating(undefined);
    }
  }

  async function copyReply(message: Message) {
    try {
      await navigator.clipboard.writeText(message.text);
      setCopyResult({ message, success: true });
    } catch {
      setCopyResult({ message, success: false });
    }
  }

  useEffect(() => {
    if (visible && proposal && !pending) reviewHeading.current?.focus();
  }, [visible, pending, proposal]);

  useEffect(() => {
    if (pending !== "chat") return;
    const timer = window.setTimeout(() => setSlow(true), 2500);
    return () => window.clearTimeout(timer);
  }, [pending]);

  useEffect(
    () => () => {
      request.current?.abort();
      upload.current?.abort();
    },
    [],
  );

  useEffect(() => {
    if (pending || proposal || !refocus.current) return;
    refocus.current = false;
    input.current?.focus();
  }, [pending, proposal]);

  useEffect(() => {
    if (!visible) return;
    const controller = new AbortController();
    void call(
      api.GET("/api/v1/assistant/history", {
        signal: controller.signal,
        params: { query: { thread_id: threadId } },
      }),
    )
      .then((history) => {
        if (controller.signal.aborted) return;
        setMessages((previous) => (previous.length ? previous : historyMessages(history)));
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Could not load previous messages.");
      });
    return () => controller.abort();
  }, [visible, threadId]);

  async function pickPaymentImage(file: File | undefined) {
    if (!file) return;
    try {
      setPaymentImage(await imageBase64(file));
      setDocumentPreview(undefined);
      setRecord(undefined);
      if (!draft.trim()) setDraft("Record this payment");
      input.current?.focus();
    } catch {
      setError("Couldn't read that image. Try a PNG or JPEG.");
    }
  }

  async function send(text: string) {
    const message = text.trim();
    if (!message || request.current || proposal || voice.state || readingDocument) return;
    const image = paymentImage;
    const controller = new AbortController();
    request.current = controller;
    refocus.current = document.activeElement === input.current;
    const question: Message = { from: "you", text: message };
    jumpToLatest();
    // Show the question at once and free the composer while the answer loads.
    setMessages((previous) => [...previous, question]);
    setDraft((current) => (current.trim() === message ? "" : current));
    setError("");
    setRetry(null);
    setPartial("");
    setSlow(false);
    setPending("chat");
    const restore = () => {
      setMessages((previous) => previous.filter((entry) => entry !== question));
      setDraft((current) => current || message);
    };
    undoSend.current = restore;
    try {
      const result = await streamChat(
        {
          message,
          language,
          ...(image && { image }),
          ...(record && { record }),
          ...(threadId && { thread_id: threadId }),
          ...(documentPreview && { document: documentPreview.document }),
        },
        controller.signal,
        (text) => {
          if (!controller.signal.aborted) setPartial((current) => current + text);
        },
      );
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
          actionId: result.action_id,
          exchangeId: result.exchange_id,
          route: result.route,
          chart: result.chart,
        },
      ]);
      setProposal(result.proposal ?? null);
      setActionId(result.action_id ?? null);
      if (image) {
        proofForApply.current = result.proposal ? image : null;
        setPaymentImage(null);
      }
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
      // A model answer spends a credit (a failed one gives it back), so the bar re-reads its count.
      void queries.invalidateQueries({ queryKey: aiCreditsKey });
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
      setActionId(null);
      const proof = proofForApply.current;
      proofForApply.current = null;
      if (proof && result.payment_id) {
        try {
          await call(
            api.PUT("/api/v1/billing/payments/{payment_id}/proof", {
              params: { path: { payment_id: result.payment_id } },
              body: { image: proof },
            }),
          );
          setMessages((previous) => [
            ...previous,
            { from: "assistant", text: "The screenshot is attached to the payment as proof." },
          ]);
        } catch (failure) {
          showError(failure, "The payment is recorded, but the proof couldn't be attached.");
        }
      }
      void queries.invalidateQueries();
    } catch (failure) {
      if (controller.signal.aborted) return;
      if (
        actionId &&
        (!(failure instanceof ApiError) || [0, 409].includes(failure.status) || failure.status >= 500)
      ) {
        try {
          const history = await call(
            api.GET("/api/v1/assistant/history", {
              signal: controller.signal,
              params: { query: { thread_id: threadId } },
            }),
          );
          const action = history.flatMap((turn) => turn.actions ?? []).find((entry) => entry.id === actionId);
          if (!controller.signal.aborted && action && action.status !== "pending") {
            setMessages(historyMessages(history));
            setProposal(null);
            setActionId(null);
            if (action.status === "applied") void queries.invalidateQueries();
            return;
          }
        } catch {
          // The same review can be retried if its status is still unavailable.
        }
      }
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

  async function manageHistory(operation: "refresh" | "clear" | "discard") {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setManaging(true);
    try {
      if (operation === "clear") {
        await call(
          api.DELETE("/api/v1/assistant/history", {
            signal: controller.signal,
            params: { query: { thread_id: threadId } },
          }),
        );
        if (!controller.signal.aborted) setMessages([]);
      } else {
        if (operation === "discard" && actionId) {
          await call(
            api.DELETE("/api/v1/assistant/actions/{action_id}", {
              params: { path: { action_id: actionId } },
              signal: controller.signal,
            }),
          );
        }
        if (operation === "refresh" || actionId) {
          const history = await call(
            api.GET("/api/v1/assistant/history", {
              signal: controller.signal,
              params: { query: { thread_id: threadId } },
            }),
          );
          if (!controller.signal.aborted) setMessages(historyMessages(history));
        }
      }
      if (controller.signal.aborted) return;
      setProposal(null);
      setActionId(null);
      setError("");
      setRetry(null);
    } catch (failure) {
      if (!controller.signal.aborted) setError(chatError(failure));
    } finally {
      request.current = null;
      if (!controller.signal.aborted) {
        setConfirmClear(false);
        setManaging(false);
      }
    }
  }

  async function readDocument(file: File) {
    upload.current?.abort();
    const controller = new AbortController();
    upload.current = controller;
    setReadingDocument(true);
    setError("");
    try {
      const preview = await call(
        api.POST("/api/v1/assistant/documents/preview", {
          body: { file: file.name },
          bodySerializer: () => {
            const form = new FormData();
            form.append("file", file);
            return form;
          },
          signal: controller.signal,
        }),
      );
      if (!controller.signal.aborted) {
        setDocumentPreview(preview);
        setPaymentImage(null);
        setRecord(undefined);
        setDraft((current) =>
          current && current !== initialEntry?.prompt ? current : "Summarize this document",
        );
        input.current?.focus();
      }
    } catch (failure) {
      if (!controller.signal.aborted) setError(chatError(failure));
    } finally {
      if (upload.current === controller) {
        upload.current = null;
        setReadingDocument(false);
      }
    }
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

  const content = (
    <>
      <header className="border-line bg-surface shrink-0 border-b">
        <div
          className={cn(
            "bg-oxblood text-paper flex min-h-16 items-center gap-2.5 px-3 py-2.5 sm:px-4",
            fullPage && "pt-[calc(0.625rem+env(safe-area-inset-top))]",
          )}
        >
          <span className="bg-champagne-subtle text-burgundy grid size-8 shrink-0 place-items-center rounded-xl">
            <Sparkles aria-hidden className="size-4" />
          </span>
          {fullPage ? (
            <>
              <Link
                href="/dashboard"
                aria-label="Back to dashboard"
                className="order-first grid size-11 place-items-center rounded-xl hover:bg-white/15"
              >
                <ArrowLeft aria-hidden className="size-5" />
              </Link>
              <h1 className="text-paper min-w-0 flex-1 text-base font-bold tracking-tight">
                Studio assistant
              </h1>
            </>
          ) : (
            <DialogTitle className="text-paper min-w-0 flex-1 font-bold tracking-tight">
              Studio assistant
            </DialogTitle>
          )}
          {fullPage && (
            <Button
              type="button"
              size="icon"
              variant="ghost"
              aria-label="Language settings"
              aria-controls={languageControlsId}
              aria-expanded={showLanguages}
              className="size-11 shrink-0 rounded-lg text-inherit hover:bg-white/15 hover:text-inherit md:hidden"
              onClick={() => setShowLanguages((current) => !current)}
            >
              <Languages aria-hidden className="size-4" />
            </Button>
          )}
          <DropdownMenu>
            <DropdownMenuTrigger
              render={
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label="History"
                  className={cn(
                    "gap-1.5 rounded-lg text-inherit hover:bg-white/15 hover:text-inherit",
                    fullPage && "max-md:size-11 max-md:px-0",
                  )}
                />
              }
            >
              <History aria-hidden className="size-4" />
              <span className={cn(fullPage && "hidden md:inline")}>History</span>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem
                disabled={Boolean(pending || managing)}
                onClick={() => {
                  setFindOpen(false);
                  setShowChats(true);
                }}
              >
                <MessageCircle aria-hidden className="size-4" />
                Chats
              </DropdownMenuItem>
              <DropdownMenuItem
                onClick={() => {
                  setShowChats(false);
                  setFindOpen(true);
                }}
              >
                <Search aria-hidden className="size-4" />
                Find in chat
              </DropdownMenuItem>
              <DropdownMenuItem
                disabled={Boolean(pending || managing)}
                onClick={() => void manageHistory("refresh")}
              >
                Refresh history and actions
              </DropdownMenuItem>
              <DropdownMenuItem
                render={
                  <a
                    href={
                      threadId
                        ? `/api/v1/assistant/history/export?thread_id=${encodeURIComponent(threadId)}`
                        : "/api/v1/assistant/history/export"
                    }
                  />
                }
              >
                Download history
              </DropdownMenuItem>
              <DropdownMenuItem disabled={Boolean(pending || managing)} onClick={() => setConfirmClear(true)}>
                Clear chat history
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          {!fullPage && (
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
          )}
        </div>
        <div
          id={languageControlsId}
          className={cn(
            "grid grid-cols-2 gap-2 px-3 py-2.5 sm:px-4",
            fullPage && !showLanguages && "max-md:hidden",
          )}
        >
          <div className="min-w-0 space-y-1">
            <label htmlFor={languageId} className="text-ink-soft text-xs font-medium">
              Reply in
            </label>
            <NativeSelect
              id={languageId}
              value={language}
              disabled={pending !== null || proposal !== null || settings.save.isPending}
              onChange={(event) => {
                const value = event.target.value as ResponseLanguage;
                if (identity) settings.save.mutate({ reply_language: value });
                else setLanguage(value);
              }}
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
              disabled={voice.state !== null || settings.save.isPending}
              onChange={(event) => {
                const value = event.target.value as VoiceLanguage;
                if (identity) settings.save.mutate({ speech_language: value });
                else setVoiceLanguage(value);
              }}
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
          {identity && (
            <label className="col-span-2 flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={settings.value.studio_check_in}
                disabled={settings.save.isPending}
                onChange={(event) => settings.save.mutate({ studio_check_in: event.target.checked })}
              />
              Show studio check-in
            </label>
          )}
          {settings.save.isError && (
            <p role="alert" className="text-destructive col-span-2 text-xs">
              Could not save assistant preferences.
            </p>
          )}
        </div>
        <AiCreditsMeter className="px-3 pb-2.5 sm:px-4" />
      </header>

      {settings.checkIn?.length ? (
        <section aria-label="Studio check-in" className="border-line shrink-0 border-b px-3 py-2">
          <h2 className="text-ink-soft text-xs font-semibold">Studio check-in</h2>
          <div className="mt-1 flex flex-wrap gap-1">
            {settings.checkIn.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={buttonVariants({ variant: "outline", size: "sm" })}
              >
                {item.label}
              </Link>
            ))}
          </div>
        </section>
      ) : null}
      {showChats && (
        <AssistantChats current={threadId} onSelect={selectThread} onClose={() => setShowChats(false)} />
      )}
      {findOpen && (
        <section aria-label="Find in chat" className="border-line bg-paper shrink-0 space-y-2 border-b p-3">
          <div className="flex items-center gap-2">
            <label htmlFor={findInputId} className="sr-only">
              Search chat messages
            </label>
            <input
              ref={findInput}
              id={findInputId}
              type="search"
              value={findText}
              onChange={(event) => setFindText(event.target.value)}
              placeholder="Find a word or phrase"
              className="border-line bg-paper focus-visible:ring-ring min-w-0 flex-1 rounded-lg border px-2.5 py-2 text-base focus-visible:ring-2 focus-visible:outline-none sm:text-sm"
            />
            <Button
              type="button"
              size="icon-sm"
              variant="ghost"
              aria-label="Close chat search"
              onClick={() => setFindOpen(false)}
            >
              <X aria-hidden className="size-4" />
            </Button>
          </div>
          {findQuery &&
            (findMatches.length > 0 ? (
              <ul className="max-h-28 space-y-0.5 overflow-auto" aria-label="Matching messages">
                {findMatches.map(({ index, from, snippet }) => (
                  <li key={index}>
                    <button
                      type="button"
                      className="hover:bg-surface-sunken w-full truncate rounded-md px-2 py-1.5 text-left text-sm"
                      onClick={() => goToMatch(index)}
                    >
                      <span className="text-ink-soft me-2 text-xs font-semibold">
                        {from === "you" ? "You" : "Assistant"}
                      </span>
                      {snippet}
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p role="status" className="text-ink-soft text-xs">
                No matching messages in this view.
              </p>
            ))}
        </section>
      )}

      <div className="bg-surface-sunken relative min-h-0 flex-1">
        <div
          ref={list}
          onScroll={(event) => {
            const area = event.currentTarget;
            followLatest.current = area.scrollHeight - area.scrollTop - area.clientHeight < 64;
            setShowLatest(!followLatest.current);
          }}
          className="h-full overflow-y-auto overscroll-contain px-3 py-5 sm:px-5"
        >
          {confirmClear && (
            <section
              aria-label="Confirm history deletion"
              className="border-line mb-4 space-y-2 rounded-lg border p-3"
            >
              <p>Delete your saved chats and pending reviews for this studio?</p>
              <Button size="sm" variant="ghost" disabled={managing} onClick={() => setConfirmClear(false)}>
                Cancel
              </Button>
              <Button
                size="sm"
                variant="destructive"
                disabled={managing || Boolean(pending)}
                onClick={() => void manageHistory("clear")}
              >
                Delete history
              </Button>
            </section>
          )}
          {!fullPage && (
            <DialogDescription className="sr-only">
              Ask about studio bookings, tasks, leads or clients.
            </DialogDescription>
          )}
          {messages.length === 0 && pending !== "chat" ? (
            <div className="mx-auto max-w-xl space-y-5 py-2">
              <div className="space-y-2">
                <h2 className="text-ink text-2xl font-bold tracking-tight text-balance sm:text-3xl">
                  How can I help?
                </h2>
                <p className="text-ink-soft max-w-sm text-sm leading-relaxed">
                  Ask about your studio or choose a task to get started.
                </p>
              </div>
              <div className="grid grid-cols-2 gap-2">
                {SUGGESTIONS.map(({ title, prompt, icon: Icon }) => (
                  <Button
                    key={title}
                    type="button"
                    variant="outline"
                    className="border-line bg-paper hover:bg-champagne-subtle h-auto min-h-14 w-full justify-start gap-2 rounded-xl px-2.5 py-2 text-left whitespace-normal sm:px-3"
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
                    <span className="bg-champagne-subtle text-burgundy grid size-7 shrink-0 place-items-center rounded-lg">
                      <Icon aria-hidden className="size-3.5" />
                    </span>
                    <span className="leading-snug">{title}</span>
                  </Button>
                ))}
              </div>
            </div>
          ) : null}

          <div
            role="log"
            aria-label="Assistant conversation"
            className="mx-auto flex max-w-2xl flex-col gap-3.5"
          >
            {messages.map((message, index) => (
              <div
                key={index}
                data-message-index={index}
                tabIndex={-1}
                className={cn(
                  "focus:ring-ring min-w-0 rounded-2xl px-3.5 py-2.5 text-sm focus:ring-2 focus:outline-none",
                  message.from === "you"
                    ? "bg-oxblood text-paper max-w-[88%] self-end rounded-br-sm"
                    : "border-line bg-paper w-fit max-w-full self-start rounded-bl-sm border sm:max-w-[96%]",
                )}
              >
                {message.from === "assistant" ? (
                  <>
                    <div className="text-ink-soft mb-2 flex items-center justify-between gap-6">
                      <span className="inline-flex items-center gap-1.5 text-xs font-semibold">
                        <Sparkles aria-hidden className="text-burgundy size-3.5" /> Studio assistant
                      </span>
                      <Button
                        type="button"
                        size="icon-sm"
                        variant="ghost"
                        aria-label="Copy reply"
                        title="Copy reply"
                        className="-my-1.5 -me-1 shrink-0"
                        onClick={() => void copyReply(message)}
                      >
                        <CopyMorphIcon copied={copyResult?.message === message && copyResult.success} />
                      </Button>
                    </div>
                    <AssistantReply text={message.text} />
                    {index === messages.length - 1 &&
                      message.route &&
                      !message.actionId &&
                      !message.actions?.length &&
                      !message.choices?.length &&
                      !record &&
                      !documentPreview &&
                      !paymentImage &&
                      messages[index - 1]?.from === "you" && (
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          className="mt-1 text-xs"
                          disabled={Boolean(pending || proposal)}
                          onClick={() => void send(messages[index - 1].text)}
                        >
                          <RotateCcw aria-hidden className="size-3.5" /> Regenerate answer
                        </Button>
                      )}

                    {message.chart && <ReplyChart chart={message.chart} />}
                    {message.exchangeId && (
                      <div className="mt-1 flex gap-1" aria-label="Reply feedback">
                        <Button
                          type="button"
                          size="icon-sm"
                          variant="ghost"
                          aria-label="Helpful reply"
                          aria-pressed={message.feedback === "helpful"}
                          disabled={Boolean(rating)}
                          onClick={() => void rateReply(message, "helpful")}
                        >
                          <ThumbsUp aria-hidden className="size-4" />
                        </Button>
                        <Button
                          type="button"
                          size="icon-sm"
                          variant="ghost"
                          aria-label="Unhelpful reply"
                          aria-pressed={message.feedback === "unhelpful"}
                          disabled={Boolean(rating)}
                          onClick={() => void rateReply(message, "unhelpful")}
                        >
                          <ThumbsDown aria-hidden className="size-4" />
                        </Button>
                      </div>
                    )}
                    {copyResult?.message === message && (
                      <p role="status" className="text-ink-muted mt-1 text-xs">
                        {copyResult.success
                          ? "Reply copied"
                          : "Couldn’t copy. Select the reply text to copy it."}
                      </p>
                    )}
                    {message.actions?.map((action) => (
                      <section
                        key={action.id}
                        className="border-line mt-2 border-t pt-2"
                        aria-label="Action status"
                      >
                        <p className="font-medium">{action.summary}</p>
                        <p className="text-ink-soft text-xs capitalize">{action.status}</p>
                        {action.status === "pending" && action.proposal && (
                          <Button
                            size="sm"
                            variant="outline"
                            className="mt-2"
                            disabled={Boolean(pending || proposal || managing)}
                            onClick={() => {
                              setActionId(action.id);
                              setProposal(action.proposal ?? null);
                            }}
                          >
                            Resume review
                          </Button>
                        )}
                        {action.status === "pending" &&
                          action.choices?.map((choice) => (
                            <Button
                              key={choice.proposal.token}
                              size="sm"
                              variant="outline"
                              className="mt-2"
                              disabled={Boolean(pending || proposal || managing)}
                              onClick={() => {
                                setActionId(action.id);
                                setProposal(choice.proposal);
                              }}
                            >
                              {choice.label}
                            </Button>
                          ))}
                      </section>
                    ))}
                    <ReplyLinks
                      links={message.links}
                      sources={message.route === "analysis"}
                      onFollowUp={
                        draft.trim() || pending || proposal || voice.state || managing
                          ? undefined
                          : (label, url) => {
                              const selected = assistantEntryForPath(url)?.record;
                              setRecord(selected);
                              setDraft(
                                selected
                                  ? `Summarize this ${selected.kind}`
                                  : `Tell me more about “${label}” and any related bookings or tasks.`.slice(
                                      0,
                                      2000,
                                    ),
                              );
                              input.current?.focus();
                            }
                      }
                    />
                    {message.choices?.map(({ label, proposal: choice }) => (
                      <Button
                        key={choice.token}
                        type="button"
                        variant="outline"
                        size="sm"
                        className="mt-2"
                        disabled={Boolean(pending || proposal || voice.state)}
                        onClick={() => {
                          setActionId(message.actionId ?? null);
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
                  <>
                    <span className="sr-only">You</span>
                    <p dir="auto" className="leading-relaxed wrap-break-word whitespace-pre-wrap">
                      {message.text}
                    </p>
                    <button
                      type="button"
                      className="mt-1 text-xs underline-offset-2 hover:underline focus-visible:underline"
                      disabled={Boolean(pending)}
                      onClick={() => {
                        setDraft(message.text);
                        input.current?.focus();
                      }}
                    >
                      Edit and ask again
                    </button>
                  </>
                )}
              </div>
            ))}
          </div>

          {proposal ? (
            <section
              aria-label="Proposed changes"
              className="border-line bg-paper mx-auto mt-4 max-w-2xl rounded-2xl border"
            >
              <div className="border-line bg-champagne-subtle rounded-t-2xl border-b px-4 py-3.5">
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
                      <span className="bg-surface-sunken text-ink-soft min-w-0 rounded-lg p-2 break-words whitespace-pre-wrap">
                        <span className="mb-1 block text-xs font-semibold">Before</span>
                        {before || "Empty"}
                      </span>
                      <ArrowRight aria-hidden className="text-ink-muted mt-2.5 size-4" />
                      <span className="bg-champagne-subtle text-ink min-w-0 rounded-lg p-2 break-words whitespace-pre-wrap">
                        <span className="text-burgundy mb-1 block text-xs font-semibold">After</span>
                        {after || "Empty"}
                      </span>
                    </dd>
                  </div>
                ))}
              </dl>
              <div className="border-line bg-paper sticky bottom-0 flex flex-wrap justify-end gap-2 rounded-b-2xl border-t px-4 py-3">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={pending !== null || managing}
                  onClick={() => void manageHistory("discard")}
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
              className="border-line bg-paper text-ink-soft mt-3 inline-flex items-center gap-2.5 rounded-2xl rounded-bl-sm border px-3.5 py-2.5 text-sm"
            >
              <Sparkles aria-hidden className="text-rani size-3.5" />
              <span className="sr-only">Studio assistant is thinking. </span>
              <span aria-hidden className="inline-flex items-center gap-1 py-1">
                {[0, 160, 320].map((delay) => (
                  <span
                    key={delay}
                    style={{ animationDelay: `${delay}ms` }}
                    className="typing-dot bg-rani size-1.5 rounded-full"
                  />
                ))}
              </span>
              {slow ? "Still working on it…" : "Thinking…"}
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
        {showLatest && !proposal && (
          <Button
            type="button"
            size="sm"
            variant="outline"
            className="bg-paper shadow-overlay absolute right-4 bottom-3 rounded-full"
            onClick={jumpToLatest}
          >
            <ArrowDown aria-hidden className="size-4" /> Jump to latest
          </Button>
        )}
      </div>

      <form
        onSubmit={ask}
        className={cn(
          "border-line bg-surface shrink-0 space-y-2 border-t p-3",
          fullPage && "pb-[max(0.75rem,env(safe-area-inset-bottom))]",
        )}
      >
        <input
          ref={fileInput}
          type="file"
          accept=".pdf,.docx,.txt,.md"
          aria-label="Select assistant document"
          className="hidden"
          onChange={(event) => {
            const file = event.currentTarget.files?.[0];
            event.currentTarget.value = "";
            if (file) void readDocument(file);
          }}
        />
        {readingDocument && (
          <p role="status" className="text-ink-soft text-xs">
            Uploading and reading document…
          </p>
        )}
        {documentPreview && (
          <div className="text-ink-soft mx-auto flex max-w-2xl items-center gap-2 text-xs">
            <span className="min-w-0 truncate" title={documentPreview.document.name}>
              {documentPreview.document.name}
            </span>
            {documentPreview.truncated && <span>Preview is limited to the beginning.</span>}
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={Boolean(pending)}
              onClick={() => {
                setDocumentPreview(undefined);
                setDraft((current) => (current === "Summarize this document" ? "" : current));
              }}
            >
              Remove document
            </Button>
          </div>
        )}
        {record && (
          <div className="text-ink-soft mx-auto flex max-w-2xl items-center gap-2 text-xs">
            <span className="bg-champagne-subtle text-ink rounded-md px-2 py-1">Attached {record.kind}</span>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={Boolean(pending || proposal)}
              onClick={() => {
                setRecord(undefined);
                if (draft === `Summarize this ${record.kind}`) setDraft("");
                input.current?.focus();
              }}
            >
              Remove record
            </Button>
          </div>
        )}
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
        {paymentImage ? (
          <div className="border-line bg-surface-sunken mx-auto flex max-w-2xl items-center gap-3 rounded-xl border p-2">
            {/* eslint-disable-next-line @next/next/no-img-element -- a local data URL, not a remote image */}
            <img
              src={`data:image/jpeg;base64,${paymentImage}`}
              alt="Attached payment screenshot"
              className="size-12 rounded-lg object-cover"
            />
            <p className="text-ink-soft min-w-0 flex-1 text-xs">
              Payment proof attached. The assistant reads the amount, date and method, and keeps the image
              with the payment.
            </p>
            <Button
              type="button"
              size="icon-sm"
              variant="ghost"
              aria-label="Remove payment screenshot"
              disabled={pending !== null}
              onClick={() => setPaymentImage(null)}
            >
              <X aria-hidden />
            </Button>
          </div>
        ) : null}
        <input
          ref={paymentFiles}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          onChange={(event) => {
            void pickPaymentImage(event.target.files?.[0]);
            event.target.value = "";
          }}
        />
        <input
          ref={paymentCamera}
          type="file"
          accept="image/*"
          capture="environment"
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          onChange={(event) => {
            void pickPaymentImage(event.target.files?.[0]);
            event.target.value = "";
          }}
        />
        <div className="border-line bg-paper focus-within:border-ring/60 mx-auto flex max-w-2xl flex-wrap items-center gap-1 rounded-2xl border p-1.5">
          <label htmlFor={questionId} className="sr-only">
            Ask the studio assistant
          </label>
          <Textarea
            ref={input}
            data-assistant-composer=""
            id={questionId}
            dir="auto"
            className="[field-sizing:content] max-h-32 min-h-10 w-full min-w-0 resize-none border-transparent bg-transparent px-2.5 py-2 text-base leading-6 shadow-none focus-visible:border-transparent focus-visible:ring-0 sm:text-sm"
            rows={1}
            value={draft}
            maxLength={2000}
            disabled={pending === "apply" || proposal !== null || voice.state !== null}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={submitOnEnter}
            enterKeyHint="send"
            placeholder={proposal ? "Review the changes first" : "Ask or request a change"}
          />
          <DropdownMenu>
            <DropdownMenuTrigger
              disabled={pending !== null || proposal !== null || voice.state !== null}
              render={
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  className="text-ink-soft size-11 shrink-0 rounded-xl"
                  aria-label="Add attachment"
                />
              }
            >
              <Paperclip aria-hidden className="size-4" />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" side="top" className="w-auto min-w-48">
              <DropdownMenuItem disabled={readingDocument} onClick={() => fileInput.current?.click()}>
                PDF, Word or text
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => setAttachmentKind("client")}>
                Customer message
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => setAttachmentKind("expense")}>
                Bill or receipt
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => setAttachmentKind("services")}>Rate card</DropdownMenuItem>
              <DropdownMenuItem onClick={() => paymentFiles.current?.click()}>
                Payment screenshot
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => paymentCamera.current?.click()}>
                Photo of payment
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          <Button
            type="button"
            size="icon"
            variant={voice.state === "recording" ? "destructive" : "ghost"}
            className="size-11 shrink-0 rounded-xl"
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
              className="ms-auto size-11 shrink-0 rounded-xl"
              aria-label="Stop answer"
              onClick={stop}
            >
              <Square aria-hidden className="size-4" />
            </Button>
          ) : (
            <Button
              type="submit"
              size="icon"
              className="ms-auto size-11 shrink-0 rounded-xl"
              aria-label="Send question"
              disabled={
                !draft.trim() ||
                pending !== null ||
                proposal !== null ||
                voice.state !== null ||
                readingDocument
              }
            >
              <ArrowUp aria-hidden className="size-4" />
            </Button>
          )}
        </div>
      </form>
    </>
  );

  if (fullPage) {
    return (
      <section
        ref={page}
        data-slot="assistant-page"
        className="bg-paper text-ink border-line mx-auto flex h-[var(--assistant-viewport-height,100dvh)] min-h-0 w-full max-w-3xl flex-col overflow-hidden md:border-x"
      >
        {content}
      </section>
    );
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
      <Link
        href="/assistant"
        aria-label="Studio assistant"
        className={buttonVariants({
          size: "icon",
          className:
            "shadow-overlay fixed right-4 bottom-[max(1rem,env(safe-area-inset-bottom))] z-40 size-14 rounded-full md:hidden",
        })}
      >
        <MessageCircle aria-hidden className="size-6" />
      </Link>
      <DialogTrigger
        render={
          <Button
            type="button"
            size="icon"
            aria-label="Studio assistant"
            aria-keyshortcuts="Alt+Shift+A"
            title="Studio assistant (Alt+Shift+A)"
            data-slot="assistant-launcher"
            className="shadow-overlay fixed right-6 bottom-[max(1rem,env(safe-area-inset-bottom))] z-40 hidden size-14 rounded-full md:inline-flex"
          />
        }
      >
        {open ? <Minus aria-hidden className="size-6" /> : <MessageCircle aria-hidden className="size-6" />}
      </DialogTrigger>
      <DialogPortal>
        <DialogPrimitive.Popup
          data-slot="assistant-panel"
          initialFocus={proposal ? reviewHeading : undefined}
          className="border-line bg-paper text-ink shadow-overlay fixed right-6 bottom-[calc(max(1rem,env(safe-area-inset-bottom))+4.25rem)] z-50 hidden h-[min(42rem,calc(100dvh-6rem-env(safe-area-inset-bottom)))] w-[30rem] origin-bottom flex-col overflow-hidden rounded-2xl border outline-none data-ending-style:scale-95 data-ending-style:opacity-0 data-starting-style:scale-95 data-starting-style:opacity-0 motion-safe:transition-[scale,opacity] motion-safe:duration-150 md:flex"
        >
          {content}
        </DialogPrimitive.Popup>
      </DialogPortal>
    </Dialog>
  );
}

function chatError(failure: unknown) {
  if (!(failure instanceof ApiError)) return "Couldn’t get an answer. Try again.";
  if (failure.code === "assistant_busy")
    return "Still answering your last question. Wait for it, then ask again.";
  // The server's message gives the reset date and whether to add credits or upgrade; the credits bar
  // in this panel shows the button for it.
  if (failure.code === "ai_credits_exhausted") return failure.message;
  return failure.message;
}
