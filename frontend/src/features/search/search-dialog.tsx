"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowUp,
  ArrowUpRight,
  ClipboardList,
  Contact,
  FileText,
  Images,
  ReceiptText,
  Search,
  Settings,
  Sparkles,
  type LucideIcon,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { TONE_TILE } from "@/components/shared/tone";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { AssistantReply } from "@/features/assistant/assistant-reply";
import { useCan, useMe } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDisplayName } from "@/lib/format";
import { cn } from "@/lib/utils";
import { findDestinations } from "./destinations";

type Kind = keyof S["SearchResults"];
type Result = Pick<S["SearchHit"], "id" | "title" | "subtitle"> & { href: string };
const GROUPS: { kind: Kind; label: string; icon: LucideIcon; href: (h: S["SearchHit"]) => string }[] = [
  { kind: "bookings", label: "Bookings", icon: ClipboardList, href: (h) => `/bookings/${h.id}` },
  { kind: "clients", label: "Clients", icon: Contact, href: (h) => `/clients/${h.id}#c-bookings` },
  { kind: "invoices", label: "Invoices", icon: ReceiptText, href: (h) => `/billing/invoices/${h.id}` },
  {
    kind: "quotations",
    label: "Quotations",
    icon: FileText,
    href: (h) => (h.order_id ? `/bookings/${h.order_id}?tab=quotation` : "/billing/quotations"),
  },
  {
    kind: "galleries",
    label: "Galleries",
    icon: Images,
    href: (h) => (h.order_id ? `/bookings/${h.order_id}?tab=selection` : "/galleries"),
  },
];

/** Questions Slate answers from studio data, shown before anything is typed; money ones need billing. */
const SUGGESTIONS: { text: string; billing?: boolean }[] = [
  { text: "Which weddings are coming up this month?" },
  { text: "Who still owes us money?", billing: true },
  { text: "How much did we collect this month?", billing: true },
  { text: "Which functions have no crew assigned?" },
  { text: "Which galleries are waiting for the client's selection?" },
];

/** Waits until typing pauses, so each keystroke doesn't hit the server. */
function useSettled(value: string, ms = 250) {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setSettled(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return settled;
}

/**
 * Search across the studio: clients, bookings, invoices, quotations and galleries, grouped. Opens
 * with the sidebar's Search button or Ctrl/Cmd + K; arrow keys move, Enter opens.
 */
export function SearchDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const router = useRouter();
  const can = useCan();
  const me = useMe();
  const [text, setText] = useState("");
  const [active, setActive] = useState(0);
  const question = text.trim();
  const navigation = question.match(
    /^(?:where (?:is|are|can i find|do i find)|(?:please )?(?:open|go to|take me to|navigate to))\s+(?:(?:the|my|our)\s+)?(.+?)\??$/i,
  );
  const destinations = findDestinations(navigation?.[1] ?? question, can).map((hit) => ({
    ...hit,
    id: hit.href,
  }));
  const asksQuestion =
    !(navigation && destinations.length > 0) &&
    (question.endsWith("?") ||
      /^(how|who|what|when|where|why|which|is|are|do|does|can|could|would|calculate|summarize|compare|total|tell|show|list|give|make|write|explain)\s/i.test(
        question,
      ));
  const answer = useMutation({
    mutationFn: (message: string) =>
      call(api.POST("/api/v1/search/answer", { body: { message, language: "auto" } })),
  });
  const sources = answer.data?.sources ?? [];
  const showingAnswer = open && answer.variables === question;
  const q = useSettled(text.trim());
  const results = useQuery({
    queryKey: ["search", me.active_studio?.id, q],
    enabled: open && !asksQuestion && q.length >= 2 && q.length <= 100,
    queryFn: () => call(api.GET("/api/v1/search", { params: { query: { q } } })),
  });
  const currentResults = q === text.trim() && !results.isError ? results.data : undefined;
  const groups: { label: string; icon: LucideIcon; hits: Result[] }[] = [
    { label: "Settings and pages", icon: Settings, hits: destinations },
    ...GROUPS.map((group) => ({
      label: group.label,
      icon: group.icon,
      hits: (currentResults?.[group.kind] ?? []).map((hit) => ({
        ...hit,
        title: group.kind === "invoices" ? hit.title : formatDisplayName(hit.title),
        href: group.href(hit),
      })),
    })),
  ];
  const flat = (asksQuestion ? [] : groups).flatMap(({ hits }) => hits);
  const listRef = useRef<HTMLDivElement>(null);
  const suggestions = SUGGESTIONS.filter((s) => !s.billing || can("billing.manage"));

  function ask(suggestion: string) {
    setText(suggestion);
    answer.mutate(suggestion);
  }

  function go(href: string) {
    onOpenChange(false);
    setText("");
    router.push(href);
  }

  function onKey(e: React.KeyboardEvent) {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const next = flat.length ? (active + (e.key === "ArrowDown" ? 1 : -1) + flat.length) % flat.length : 0;
      setActive(next);
      listRef.current?.querySelector(`[data-index="${next}"]`)?.scrollIntoView({ block: "nearest" });
    }
    if (e.key === "Enter" && !e.nativeEvent.isComposing && asksQuestion) {
      e.preventDefault();
      if (!answer.isPending) answer.mutate(question);
      return;
    }
    if (e.key === "Enter" && flat[active]) {
      e.preventDefault();
      go(flat[active].href);
    }
  }

  let index = -1;
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) answer.reset();
        onOpenChange(next);
      }}
    >
      <DialogContent className="top-[12vh] translate-y-0 gap-0 p-0 sm:max-w-xl">
        <header className="bg-hero relative flex items-center gap-3 rounded-t-lg px-4 pt-4 pr-14 pb-4">
          <span
            className={cn(TONE_TILE.brand, "grid size-10 shrink-0 place-items-center rounded-xl")}
            aria-hidden
          >
            <Sparkles className="size-5" />
          </span>
          <div className="min-w-0">
            <DialogTitle>Search your studio</DialogTitle>
            <DialogDescription className="text-ink-soft text-caption">
              Find a booking, client or page, or ask Slate about your studio.
            </DialogDescription>
          </div>
          <span className="rule-accent absolute inset-x-4 bottom-0 h-px" aria-hidden />
        </header>
        <div className="border-input focus-within:border-burgundy focus-within:ring-burgundy mx-4 mt-4 flex min-w-0 items-center gap-2 rounded-lg border py-1 pr-1 pl-3 focus-within:ring-2">
          <Search className="text-ink-muted size-4 shrink-0" aria-hidden />
          <input
            autoFocus
            aria-label="Search studio records and settings"
            role="combobox"
            aria-expanded={flat.length > 0}
            aria-autocomplete="list"
            aria-controls={flat.length ? "search-results" : undefined}
            aria-activedescendant={flat[active] ? `search-hit-${active}` : undefined}
            placeholder="Find a page or record, or ask a question"
            maxLength={500}
            className="text-ink placeholder:text-ink-muted h-10 w-full min-w-0 bg-transparent text-base outline-none md:text-sm"
            value={text}
            onChange={(e) => {
              answer.reset();
              setText(e.target.value);
              setActive(0);
            }}
            onKeyDown={onKey}
          />
          {asksQuestion && question ? (
            <Button
              type="button"
              size="sm"
              className="shrink-0"
              aria-label="Ask Slate"
              tooltip={false}
              state={showingAnswer && answer.isPending ? "pending" : "idle"}
              disabled={showingAnswer && answer.isPending}
              onClick={() => answer.mutate(question)}
            >
              <Sparkles aria-hidden />
              Ask
            </Button>
          ) : null}
        </div>
        <div
          ref={listRef}
          id={flat.length ? "search-results" : undefined}
          role={flat.length ? "listbox" : undefined}
          aria-label={flat.length ? "Search results" : undefined}
          className="max-h-[55dvh] overflow-y-auto p-2"
        >
          {asksQuestion ? (
            <div className="space-y-3 px-4 py-4 text-sm">
              {showingAnswer && answer.isPending ? <p role="status">Looking up studio information…</p> : null}
              {showingAnswer && answer.isError ? (
                <p role="alert">Couldn’t answer this question. Try again in a moment.</p>
              ) : null}
              {showingAnswer && answer.data ? (
                <>
                  <div role="status">
                    <AssistantReply text={answer.data.answer} />
                  </div>
                  {sources.length ? (
                    <ul aria-label="Answer sources" className="flex flex-wrap gap-2">
                      {sources.map((source) => (
                        <li key={`${source.href}-${source.title}`}>
                          <button
                            type="button"
                            className="border-line text-burgundy hover:bg-surface-sunken inline-flex min-h-9 items-center gap-2 rounded-lg border px-3 font-semibold"
                            onClick={() => go(source.href)}
                          >
                            {source.title}
                            <ArrowUpRight className="size-3.5" aria-hidden />
                          </button>
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </>
              ) : null}
              {!showingAnswer ? (
                <p className="text-ink-muted">
                  Press <kbd className="text-ink font-semibold">Enter</kbd> or{" "}
                  <span className="font-semibold">Ask</span> and Slate answers from your studio&rsquo;s
                  records.
                </p>
              ) : null}
            </div>
          ) : question.length > 100 ? (
            <p className="px-4 py-6 text-sm">
              Shorten the lookup or end it with a question mark to ask Slate.
            </p>
          ) : text.trim().length < 2 ? (
            <div className="px-2 py-2">
              <p className="text-ink-muted px-2 pb-1.5 text-xs font-medium">
                Type a name, number or page, or ask Slate
              </p>
              <ul aria-label="Suggested questions" className="space-y-0.5">
                {suggestions.map((s) => (
                  <li key={s.text}>
                    <button
                      type="button"
                      onClick={() => ask(s.text)}
                      className="hover:bg-champagne-subtle text-ink flex min-h-11 w-full items-center gap-3 rounded-lg px-2.5 py-2 text-left text-sm"
                    >
                      <span className="bg-rani-subtle text-rani-deep grid size-8 shrink-0 place-items-center rounded-md">
                        <Sparkles className="size-4" aria-hidden />
                      </span>
                      <span className="min-w-0 flex-1">{s.text}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ) : flat.length === 0 && (q !== text.trim() || results.isPending) ? (
            <p role="status" className="text-ink-muted px-4 py-6 text-center text-sm">
              Searching…
            </p>
          ) : flat.length === 0 && results.isError ? (
            <p role="alert" className="text-danger px-4 py-6 text-center text-sm">
              Search is unavailable. Try again in a moment.
            </p>
          ) : flat.length === 0 ? (
            <p role="status" className="text-ink-muted px-4 py-6 text-center text-sm">
              Nothing found for “{q}”.
            </p>
          ) : (
            groups.map(({ hits, label, icon: Icon }) => {
              if (!hits.length) return null;
              return (
                <div key={label} role="group" aria-label={label} className="py-1">
                  <p className="text-ink-muted px-4 pb-1 text-xs font-medium">{label}</p>
                  {hits.map((h) => {
                    index += 1;
                    const i = index;
                    return (
                      <button
                        tabIndex={-1}
                        key={h.id}
                        id={`search-hit-${i}`}
                        data-index={i}
                        type="button"
                        role="option"
                        aria-selected={i === active}
                        onMouseEnter={() => setActive(i)}
                        onClick={() => go(h.href)}
                        className={cn(
                          "flex min-h-11 w-full items-center gap-3 rounded-lg border border-transparent px-2.5 py-2 text-left",
                          i === active
                            ? "border-burgundy/45 bg-champagne-subtle"
                            : "hover:bg-surface-sunken/60",
                        )}
                      >
                        <span className="bg-surface text-burgundy border-line grid size-8 shrink-0 place-items-center rounded-md border">
                          <Icon className="size-4" aria-hidden />
                        </span>
                        <span className="min-w-0 flex-1 wrap-anywhere">
                          <span className="text-ink block text-sm font-bold">{h.title}</span>
                          {h.subtitle ? (
                            <span className="text-ink-soft text-caption block">{h.subtitle}</span>
                          ) : null}
                        </span>
                        <ArrowUpRight className="text-burgundy size-4 shrink-0" aria-hidden />
                      </button>
                    );
                  })}
                </div>
              );
            })
          )}
        </div>
        <p className="border-line text-ink-soft hidden gap-4 border-t px-4 py-2.5 text-xs md:flex">
          <span className="inline-flex items-center gap-1">
            <ArrowUp className="size-3" aria-hidden />
            <ArrowDown className="size-3" aria-hidden />
            Move
          </span>
          <span>
            <kbd>Enter</kbd> {asksQuestion ? "Ask" : "Open"}
          </span>
          <span>
            <kbd>Esc</kbd> Close
          </span>
        </p>
      </DialogContent>
    </Dialog>
  );
}

/** Opens search from anywhere with Ctrl/Cmd + K. */
export function useSearchShortcut(onOpen: () => void) {
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        onOpen();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onOpen]);
}
