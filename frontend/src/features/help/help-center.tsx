"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleHelp, MessageCircleQuestion, Search, SearchX } from "lucide-react";
import { usePathname } from "next/navigation";
import { useDeferredValue, useMemo, useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { Field } from "@/components/shared/form-layout";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Accordion, AccordionItem, AccordionPanel, AccordionTrigger } from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { showError } from "@/lib/notify";

import { FAQ, TOPIC_LABELS, type HelpTopic } from "./faq";

const KEY = ["support", "questions"] as const;

const STATUS: Record<
  S["QuestionOut"]["status"],
  { label: string; variant: "warning" | "success" | "neutral" }
> = {
  open: { label: "Waiting for an answer", variant: "warning" },
  answered: { label: "Answered", variant: "success" },
  closed: { label: "Closed", variant: "neutral" },
};

const norm = (s: string) => s.toLowerCase().normalize("NFKD");

/** Help & FAQ: searchable answers about every area, and a way to ask the Studio Slate team. */
export function HelpCenter() {
  const [query, setQuery] = useState("");
  const q = useDeferredValue(norm(query.trim()));
  const groups = useMemo(() => {
    if (!q) return FAQ;
    const words = q.split(/\s+/);
    return FAQ.map((g) => ({
      ...g,
      items: g.items.filter((i) => words.every((w) => norm(`${g.title} ${i.q} ${i.a}`).includes(w))),
    })).filter((g) => g.items.length);
  }, [q]);
  const [topic, setTopic] = useState<HelpTopic>("other");

  return (
    <div className="space-y-section">
      <Section
        look="band"
        tone="info"
        icon={CircleHelp}
        title="Common questions"
        description="How Studio Slate works, by area. Search, or open a topic."
      >
        <div className="relative max-w-xl">
          <Search
            aria-hidden
            className="text-ink-muted pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2"
          />
          <Input
            type="search"
            aria-label="Search help"
            placeholder="Search help, e.g. GST, Drive full, PIN"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="pl-9"
          />
        </div>
        {groups.length ? (
          <Accordion multiple={Boolean(q)} key={q ? "search" : "browse"}>
            {groups.map((g) => (
              <AccordionItem key={g.topic} value={g.topic}>
                <AccordionTrigger
                  title={g.title}
                  icon={g.icon}
                  summary={`${g.items.length} ${g.items.length === 1 ? "answer" : "answers"}`}
                />
                <AccordionPanel className="space-y-5">
                  {g.items.map((i) => (
                    <div key={i.q} className="space-y-1">
                      <h3 className="text-ink text-sm font-semibold">{i.q}</h3>
                      <p className="text-ink-soft max-w-prose text-sm">{i.a}</p>
                    </div>
                  ))}
                  <Button
                    variant="link"
                    className="h-auto px-0"
                    onClick={() => {
                      setTopic(g.topic);
                      document.getElementById("ask-question")?.focus();
                    }}
                  >
                    Didn&apos;t find it? Ask about {g.title.toLowerCase()}
                  </Button>
                </AccordionPanel>
              </AccordionItem>
            ))}
          </Accordion>
        ) : (
          <EmptyState
            tone="info"
            icon={SearchX}
            title="No answer for that yet"
            body="Ask us below and we'll answer you here and by email."
          />
        )}
      </Section>

      <AskForm topic={topic} onTopic={setTopic} />
      <Asked />
    </div>
  );
}

function AskForm({ topic, onTopic }: { topic: HelpTopic; onTopic: (t: HelpTopic) => void }) {
  const qc = useQueryClient();
  const page = usePathname();
  const [question, setQuestion] = useState("");
  const [error, setError] = useState<string>();
  const ask = useMutation({
    mutationFn: (body: S["QuestionIn"]) => call(api.POST("/api/v1/support/questions", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  });

  async function submit() {
    if (question.trim().length < 10) {
      setError("Tell us a little more: at least 10 characters.");
      return;
    }
    setError(undefined);
    try {
      await ask.mutateAsync({ topic, question: question.trim(), page });
      setQuestion("");
      toast.success("Question sent", {
        description: "The Studio Slate team will answer you here and by email.",
      });
    } catch (e) {
      showError(e, "Couldn't send your question.");
    }
  }

  return (
    <Section
      look="ruled"
      tone="brand"
      icon={MessageCircleQuestion}
      title="Ask the Studio Slate team"
      description="Not answered above? Write to us. The answer appears below and as an alert in the app."
    >
      <Panel>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <div className="grid gap-4 sm:grid-cols-[16rem_1fr]">
            <Field label="Topic" htmlFor="ask-topic">
              <NativeSelect
                id="ask-topic"
                value={topic}
                onChange={(e) => onTopic(e.target.value as HelpTopic)}
              >
                {Object.entries(TOPIC_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </NativeSelect>
            </Field>
            <Field label="Your question" htmlFor="ask-question" required error={error}>
              <Textarea
                id="ask-question"
                value={question}
                rows={4}
                maxLength={2000}
                placeholder="What were you trying to do, and what happened?"
                aria-invalid={Boolean(error)}
                onChange={(e) => setQuestion(e.target.value)}
              />
            </Field>
          </div>
          <div className="flex justify-end">
            <Button
              type="submit"
              state={ask.status === "idle" ? undefined : ask.status}
              disabled={ask.isPending}
            >
              Send question
            </Button>
          </div>
        </form>
      </Panel>
    </Section>
  );
}

function Asked() {
  const asked = useQuery({
    queryKey: KEY,
    queryFn: () => call(api.GET("/api/v1/support/questions")),
  });
  if (asked.isPending) return <RowsSkeleton rows={2} />;
  if (asked.isError) return <ErrorState error={asked.error} onRetry={() => asked.refetch()} />;
  if (!asked.data.length) return null;
  return (
    <Section look="ruled" id="asked" tone="info" icon={CircleHelp} title="Your studio's questions">
      <Panel flush>
        <ul className="divide-line divide-y">
          {asked.data.map((q) => (
            <li key={q.id} className="space-y-2 px-5 py-4">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={STATUS[q.status].variant}>{STATUS[q.status].label}</Badge>
                <span className="text-ink-muted text-caption">
                  {TOPIC_LABELS[q.topic]} · asked {formatDate(q.created_at)}
                </span>
              </div>
              <p className="text-ink text-sm font-medium whitespace-pre-line">{q.question}</p>
              {q.answer ? (
                <div className="bg-rani-subtle/60 rounded-lg px-4 py-3">
                  <p className="text-ink-muted text-caption mb-1">Studio Slate team</p>
                  <p className="text-ink-soft text-sm whitespace-pre-line">{q.answer}</p>
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      </Panel>
    </Section>
  );
}
