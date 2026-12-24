"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, CircleHelp, SearchX } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useDeferredValue, useMemo, useState } from "react";
import { toast } from "sonner";

import { Panel, Section } from "@/components/layout/page";
import { Field } from "@/components/shared/form-layout";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Accordion, AccordionItem, AccordionPanel, AccordionTrigger } from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SearchInput } from "@/components/ui/search-input";
import { NativeSelect } from "@/components/ui/native-select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { useCan } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";
import { showError } from "@/lib/notify";

import { HELP_QUESTIONS_KEY, helpQuestionsOptions } from "./api";
import { FAQ, TOPIC_LABELS, type FaqItem, type HelpTopic } from "./faq";

const STATUS: Record<
  S["QuestionOut"]["status"],
  { label: string; variant: "warning" | "success" | "neutral" }
> = {
  open: { label: "Waiting for an answer", variant: "warning" },
  answered: { label: "Answered", variant: "success" },
  closed: { label: "Closed", variant: "neutral" },
};

const norm = (s: string) => s.toLowerCase().normalize("NFKD");

/** The questions a studio meets first, picked from every group. */
const MOST_ASKED = FAQ.flatMap((g) => g.items.filter((i) => i.top));
const POPULAR = "popular";

/** Help & FAQ: answers by topic with search, and a form beside them to write to our team. */
export function HelpCenter() {
  const [query, setQuery] = useState("");
  const q = useDeferredValue(norm(query.trim()));
  const [tab, setTab] = useState(POPULAR);
  const [topic, setTopic] = useState<HelpTopic>("other");
  const found = useMemo(() => {
    if (!q) return [];
    const words = q.split(/\s+/);
    return FAQ.map((g) => ({
      ...g,
      items: g.items.filter((i) => words.every((w) => norm(`${g.title} ${i.q} ${i.a}`).includes(w))),
    })).filter((g) => g.items.length);
  }, [q]);
  const count = found.reduce((n, g) => n + g.items.length, 0);

  function pick(next: string) {
    setTab(next);
    setTopic(FAQ.find((g) => g.id === next)?.topic ?? "other");
  }

  return (
    <div className="gap-section grid xl:grid-cols-[minmax(0,1fr)_23rem] xl:gap-8">
      <div className="min-w-0 space-y-5">
        <SearchInput
          aria-label="Search help"
          placeholder="Search help, e.g. GST, Drive full, PIN"
          value={query}
          onValueChange={setQuery}
        />
        {q ? (
          <div className="space-y-6">
            <p role="status" className="text-ink-soft text-sm">
              {count === 0 ? "No answers found" : `${count} ${count === 1 ? "answer" : "answers"} found`}
            </p>
            {found.map((g) => (
              <section key={g.id} aria-labelledby={`found-${g.id}`} className="space-y-3">
                <h2 id={`found-${g.id}`} className="text-ink font-sans text-sm font-semibold">
                  {g.title}
                </h2>
                <Answers items={g.items} />
              </section>
            ))}
            {count === 0 ? (
              <EmptyState
                tone="info"
                icon={SearchX}
                title="No answer for that yet"
                body="Try fewer words, or write to our team and we'll answer you."
              />
            ) : null}
          </div>
        ) : (
          <Tabs value={tab} onValueChange={(v) => pick(String(v))} className="gap-5">
            <TabsList variant="pills" aria-label="Help topics">
              <TabsTrigger value={POPULAR}>Most asked</TabsTrigger>
              {FAQ.map((g) => (
                <TabsTrigger key={g.id} value={g.id}>
                  {g.title}
                </TabsTrigger>
              ))}
            </TabsList>
            <TabsContent value={POPULAR}>
              <h2 className="sr-only">Most asked</h2>
              <Answers items={MOST_ASKED} />
            </TabsContent>
            {FAQ.map((g) => (
              <TabsContent key={g.id} value={g.id}>
                <h2 className="sr-only">{g.title}</h2>
                <Answers items={g.items} />
              </TabsContent>
            ))}
          </Tabs>
        )}
      </div>

      {/* Beside the answers on wide screens, where it stays in view; under them on narrower ones. */}
      <aside aria-label="Write to us" className="min-w-0">
        <div className="xl:sticky xl:top-8">
          <AskForm topic={topic} onTopic={setTopic} />
        </div>
      </aside>
      <div className="min-w-0 empty:hidden xl:col-span-2">
        <Asked />
      </div>
    </div>
  );
}

/** Questions as rows that open in place, each with a way to the page it talks about. */
function Answers({ items }: { items: FaqItem[] }) {
  const can = useCan();
  return (
    <Accordion className="overflow-hidden">
      {items.map(({ q, a, link }) => (
        <AccordionItem key={q} value={q}>
          <AccordionTrigger title={q} />
          <AccordionPanel className="space-y-3">
            <p className="text-ink-soft max-w-prose text-sm leading-relaxed">{a}</p>
            {link && (!link.needs || can(link.needs)) ? (
              <Link
                href={link.href}
                className="text-rani-deep inline-flex min-h-11 items-center gap-1 text-sm font-semibold hover:underline md:min-h-0"
              >
                {link.label}
                <ArrowRight aria-hidden className="size-4" />
              </Link>
            ) : null}
          </AccordionPanel>
        </AccordionItem>
      ))}
    </Accordion>
  );
}

function AskForm({ topic, onTopic }: { topic: HelpTopic; onTopic: (t: HelpTopic) => void }) {
  const qc = useQueryClient();
  const page = usePathname();
  const [question, setQuestion] = useState("");
  const [error, setError] = useState<string>();
  const ask = useMutation({
    mutationFn: (body: S["QuestionIn"]) => call(api.POST("/api/v1/support/questions", { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: HELP_QUESTIONS_KEY }),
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
    <Panel>
      <h2 className="text-section text-ink font-bold">Write to the Studio Slate team</h2>
      <p className="text-ink-soft mt-1 text-sm">
        Can&apos;t find your answer? Ask us. You&apos;ll get an alert when we reply.
      </p>
      <form
        className="mt-5 space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <div className="space-y-4">
          <Field label="Topic" htmlFor="ask-topic">
            <NativeSelect
              id="ask-topic"
              className="w-full"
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
        <div>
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
  );
}

function Asked() {
  const asked = useQuery(helpQuestionsOptions());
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
