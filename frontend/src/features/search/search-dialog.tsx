"use client";

import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

type Kind = keyof S["SearchResults"];
const GROUPS: { kind: Kind; label: string; href: (h: S["SearchHit"]) => string }[] = [
  { kind: "clients", label: "Clients", href: (h) => `/clients/${h.id}` },
  { kind: "bookings", label: "Bookings", href: (h) => `/bookings/${h.id}` },
  { kind: "invoices", label: "Invoices", href: (h) => `/billing/invoices/${h.id}` },
  {
    kind: "quotations",
    label: "Quotations",
    href: (h) => (h.order_id ? `/bookings/${h.order_id}?tab=quotation` : "/billing/quotations"),
  },
  {
    kind: "galleries",
    label: "Galleries",
    href: (h) => (h.order_id ? `/bookings/${h.order_id}?tab=gallery` : "/galleries"),
  },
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
  const [text, setText] = useState("");
  const [active, setActive] = useState(0);
  const q = useSettled(text.trim());
  const results = useQuery({
    queryKey: ["search", q],
    enabled: open && q.length >= 2,
    queryFn: () => call(api.GET("/api/v1/search", { params: { query: { q } } })),
  });
  const currentResults = q === text.trim() && !results.isError ? results.data : undefined;
  const flat = GROUPS.flatMap((g) =>
    (currentResults?.[g.kind] ?? []).map((h) => ({ ...h, kind: g.kind, href: g.href(h) })),
  );
  const listRef = useRef<HTMLDivElement>(null);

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
    if (e.key === "Enter" && flat[active]) {
      e.preventDefault();
      go(flat[active].href);
    }
  }

  let index = -1;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="top-[12vh] translate-y-0 gap-0 p-0 sm:max-w-xl">
        <DialogTitle className="px-4 pt-4 pr-14 pb-3 text-base">Search your studio</DialogTitle>
        <div className="border-input focus-within:border-burgundy focus-within:ring-burgundy mx-4 flex min-w-0 items-center gap-2 rounded-lg border px-3 focus-within:ring-2">
          <Search className="text-ink-muted size-4 shrink-0" aria-hidden />
          <input
            autoFocus
            aria-label="Search clients, bookings, invoices and galleries"
            role="combobox"
            aria-expanded={flat.length > 0}
            aria-autocomplete="list"
            aria-controls={flat.length ? "search-results" : undefined}
            aria-activedescendant={flat[active] ? `search-hit-${active}` : undefined}
            placeholder="Name, phone, booking or invoice number"
            className="text-ink placeholder:text-ink-muted h-11 w-full min-w-0 bg-transparent text-base outline-none md:text-sm"
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              setActive(0);
            }}
            onKeyDown={onKey}
          />
        </div>
        <div ref={listRef} id={flat.length ? "search-results" : undefined} role={flat.length ? "listbox" : undefined} aria-label={flat.length ? "Search results" : undefined} className="max-h-[55dvh] overflow-y-auto p-2">
          {text.trim().length < 2 ? (
            <p className="text-ink-muted px-4 py-6 text-center text-sm">
              Type at least two letters or digits.
            </p>
          ) : q !== text.trim() || results.isPending ? (
            <p role="status" className="text-ink-muted px-4 py-6 text-center text-sm">Searching…</p>
          ) : results.isError ? (
            <p role="alert" className="text-danger px-4 py-6 text-center text-sm">Search is unavailable. Try again in a moment.</p>
          ) : flat.length === 0 ? (
            <p role="status" className="text-ink-muted px-4 py-6 text-center text-sm">Nothing found for “{q}”.</p>
          ) : (
            GROUPS.map((g) => {
              const hits = currentResults?.[g.kind] ?? [];
              if (!hits.length) return null;
              return (
                <div key={g.kind} role="group" aria-label={g.label} className="py-1">
                  <p className="text-ink-muted px-4 pb-1 text-xs font-medium">{g.label}</p>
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
                        onClick={() => go(g.href(h))}
                        className={cn(
                          "flex min-h-11 w-full flex-col justify-center rounded-md px-3 py-2 text-left wrap-anywhere",
                          i === active ? "bg-champagne-subtle" : "hover:bg-surface-sunken/60",
                        )}
                      >
                        <span className="text-ink text-sm font-medium">{h.title}</span>
                        {h.subtitle ? <span className="text-ink-soft text-caption">{h.subtitle}</span> : null}
                      </button>
                    );
                  })}
                </div>
              );
            })
          )}
        </div>
        <p className="border-line text-ink-soft hidden gap-4 border-t px-4 py-2.5 text-xs md:flex">
          <span><kbd>↑</kbd> <kbd>↓</kbd> Move</span>
          <span><kbd>Enter</kbd> Open</span>
          <span><kbd>Esc</kbd> Close</span>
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
