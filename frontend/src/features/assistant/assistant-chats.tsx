"use client";

import { Archive, Ellipsis, Pin, Plus, X } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

type Thread = components["schemas"]["ThreadOut"];
type ThreadUpdate = components["schemas"]["ThreadUpdate"];

export function AssistantChats({
  current,
  onSelect,
  onClose,
}: {
  current?: string;
  onSelect: (id?: string) => void;
  onClose: () => void;
}) {
  const [threads, setThreads] = useState<Thread[]>([]);
  const [filter, setFilter] = useState("");
  const [archived, setArchived] = useState(false);
  const [rename, setRename] = useState<{ id: string; title: string }>();
  const [remove, setRemove] = useState<Thread>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    void call(api.GET("/api/v1/assistant/threads", { signal: controller.signal }))
      .then((rows) => {
        if (!controller.signal.aborted) setThreads(rows);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Couldn’t load chats.");
      });
    return () => controller.abort();
  }, []);

  async function update(thread: Thread, body: ThreadUpdate) {
    setBusy(true);
    setError("");
    try {
      const saved = await call(
        api.PATCH("/api/v1/assistant/threads/{thread_id}", {
          params: { path: { thread_id: thread.id } },
          body,
        }),
      );
      setThreads((currentThreads) => currentThreads.map((item) => (item.id === thread.id ? saved : item)));
      setRename(undefined);
    } catch {
      setError("Couldn’t update this chat.");
    } finally {
      setBusy(false);
    }
  }

  async function create() {
    setBusy(true);
    setError("");
    try {
      const thread = await call(api.POST("/api/v1/assistant/threads"));
      onSelect(thread.id);
    } catch {
      setError("Couldn’t create a chat.");
    } finally {
      setBusy(false);
    }
  }

  async function deleteChat(thread: Thread) {
    setBusy(true);
    setError("");
    try {
      await call(
        api.DELETE("/api/v1/assistant/threads/{thread_id}", {
          params: { path: { thread_id: thread.id } },
        }),
      );
      if (thread.id === current) onSelect();
      else setThreads((rows) => rows.filter((row) => row.id !== thread.id));
      setRemove(undefined);
    } catch {
      setError("Couldn’t delete this chat.");
    } finally {
      setBusy(false);
    }
  }

  const visible = threads
    .filter(
      (thread) =>
        thread.archived === archived &&
        thread.title.toLocaleLowerCase().includes(filter.trim().toLocaleLowerCase()),
    )
    .sort((a, b) => Number(b.pinned) - Number(a.pinned));

  return (
    <section aria-label="Chats" className="border-line bg-paper shrink-0 space-y-2 border-b p-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">Chats</h2>
        <div className="flex gap-1">
          <Button type="button" size="sm" disabled={busy} onClick={() => void create()}>
            <Plus aria-hidden className="size-4" /> New chat
          </Button>
          <Button type="button" size="icon-sm" variant="ghost" aria-label="Close chats" onClick={onClose}>
            <X aria-hidden className="size-4" />
          </Button>
        </div>
      </div>
      <div className="flex gap-2">
        <input
          type="search"
          aria-label="Search chat titles"
          placeholder="Search chat titles"
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
          className="border-line bg-paper min-w-0 flex-1 rounded-md border px-2.5 py-1.5 text-base sm:text-sm"
        />
        <Button
          type="button"
          size="sm"
          variant={archived ? "secondary" : "outline"}
          aria-pressed={archived}
          onClick={() => setArchived((value) => !value)}
        >
          <Archive aria-hidden className="size-4" /> Archived
        </Button>
      </div>
      <ul className="max-h-32 space-y-1 overflow-auto">
        {!archived && "general".includes(filter.trim().toLocaleLowerCase()) && (
          <li>
            <Button
              type="button"
              variant={current ? "ghost" : "secondary"}
              size="sm"
              className="w-full justify-start"
              disabled={busy}
              onClick={() => onSelect()}
            >
              General
            </Button>
          </li>
        )}
        {visible.map((thread) => (
          <li key={thread.id} className="flex min-w-0 items-center gap-1">
            <Button
              type="button"
              variant={current === thread.id ? "secondary" : "ghost"}
              size="sm"
              className="min-w-0 flex-1 justify-start"
              disabled={busy}
              onClick={() => onSelect(thread.id)}
            >
              {thread.pinned && <Pin aria-hidden className="size-3.5" />}
              <span className="truncate">{thread.title}</span>
            </Button>
            <DropdownMenu>
              <DropdownMenuTrigger
                disabled={busy}
                render={
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-sm"
                    aria-label={`Manage ${thread.title}`}
                  />
                }
              >
                <Ellipsis aria-hidden className="size-4" />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuItem onClick={() => setRename({ id: thread.id, title: thread.title })}>
                  Rename
                </DropdownMenuItem>
                {!thread.archived && (
                  <DropdownMenuItem onClick={() => void update(thread, { pinned: !thread.pinned })}>
                    {thread.pinned ? "Unpin" : "Pin"}
                  </DropdownMenuItem>
                )}
                <DropdownMenuItem onClick={() => void update(thread, { archived: !thread.archived })}>
                  {thread.archived ? "Restore" : "Archive"}
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => setRemove(thread)}>Delete</DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </li>
        ))}
      </ul>
      {rename && (
        <form
          className="flex gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            const thread = threads.find(({ id }) => id === rename.id);
            if (thread && rename.title.trim()) void update(thread, { title: rename.title });
          }}
        >
          <input
            aria-label="Chat title"
            maxLength={100}
            value={rename.title}
            onChange={(event) => setRename({ ...rename, title: event.target.value })}
            className="border-line min-w-0 flex-1 rounded-md border px-2.5 text-base sm:text-sm"
          />
          <Button type="submit" size="sm" disabled={busy || !rename.title.trim()}>
            Save
          </Button>
          <Button type="button" size="sm" variant="ghost" onClick={() => setRename(undefined)}>
            Cancel
          </Button>
        </form>
      )}
      {remove && (
        <div className="flex flex-wrap items-center gap-2 text-sm" aria-label="Confirm chat deletion">
          <span>Delete this chat and its pending reviews?</span>
          <Button
            type="button"
            size="sm"
            variant="destructive"
            disabled={busy}
            onClick={() => void deleteChat(remove)}
          >
            Delete chat
          </Button>
          <Button type="button" size="sm" variant="ghost" onClick={() => setRemove(undefined)}>
            Cancel
          </Button>
        </div>
      )}
      {error && (
        <p role="alert" className="text-destructive text-sm">
          {error}
        </p>
      )}
    </section>
  );
}
