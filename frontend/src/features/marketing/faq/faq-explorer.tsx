"use client";

import { MessageCircleQuestion } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { GlassIcon } from "@/components/marketing/glass";
import { GlassPanel } from "@/components/marketing/glass-panel";
import { ctaSecondary } from "@/components/marketing/section";
import { FaqAccordion } from "@/features/marketing/pricing/faq-accordion";
import { faqGroups } from "@/features/marketing/pricing/faq-content";
import { CTA } from "@/features/marketing/site";
import { cn } from "@/lib/utils";

/**
 * The FAQ: a topic rail (a sticky side rail on desktop, a row of chips on phones) and each
 * topic's questions as accordion cards. One question is open at a time across the whole page.
 */
export function FaqExplorer() {
  const groups = useMemo(() => faqGroups(), []);
  const [active, setActive] = useState(groups[0]?.id ?? "");
  const [openQ, setOpenQ] = useState<string | null>(null);
  const ids = groups.map((g) => g.id).join(",");

  // Mark the topic whose heading is nearest the top of the screen as current.
  useEffect(() => {
    const els = ids
      .split(",")
      .map((id) => document.getElementById(id))
      .filter((el): el is HTMLElement => el !== null);
    if (els.length === 0) return;
    const io = new IntersectionObserver(
      (entries) => {
        const top = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
        if (top) setActive(top.target.id);
      },
      { rootMargin: "-20% 0px -60% 0px" },
    );
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [ids]);

  return (
    <div className="max-w-page mx-auto px-4 py-16 sm:px-6 lg:px-10 lg:py-24">
      <div className="grid gap-10 lg:grid-cols-[15rem_minmax(0,1fr)] lg:gap-16">
        <nav aria-label="FAQ topics" className="min-w-0 lg:sticky lg:top-28 lg:self-start">
          <ul className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-2 sm:-mx-6 sm:px-6 lg:mx-0 lg:flex-col lg:gap-1 lg:overflow-visible lg:px-0 lg:pb-0">
            {groups.map((g) => {
              const current = active === g.id;
              const Icon = g.icon;
              return (
                <li key={g.id} className="shrink-0">
                  <a
                    href={`#${g.id}`}
                    aria-current={current ? "true" : undefined}
                    onClick={() => setActive(g.id)}
                    className={cn(
                      "flex min-h-11 items-center gap-2.5 rounded-full border px-4 text-sm whitespace-nowrap transition-colors duration-200 lg:rounded-xl lg:px-3 lg:whitespace-normal",
                      current
                        ? "bg-site-accent text-canvas border-site-accent font-semibold"
                        : "border-canvas-line bg-canvas-high text-fg-soft hover:text-fg lg:hover:bg-fg/5 lg:border-transparent lg:bg-transparent",
                    )}
                  >
                    <Icon aria-hidden className={cn("size-4 shrink-0", !current && "text-fg-muted")} />
                    <span className="flex-1">{g.title}</span>
                  </a>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="min-w-0 space-y-14">
          {groups.map((g) => (
            <section key={g.id} id={g.id} aria-labelledby={`${g.id}-title`} className="scroll-mt-28">
              <h2
                id={`${g.id}-title`}
                className="text-fg text-3xl leading-tight font-semibold text-balance sm:text-4xl"
              >
                {g.title}
              </h2>
              <FaqAccordion items={g.items} className="mt-6" open={openQ} onOpenChange={setOpenQ} />
            </section>
          ))}

          <StillAsking />
        </div>
      </div>
    </div>
  );
}

function StillAsking() {
  return (
    <GlassPanel className="p-7 sm:p-10">
      <div className="flex flex-col gap-6 sm:flex-row sm:items-center">
        <GlassIcon icon={MessageCircleQuestion} tone="accent" />
        <div className="flex-1">
          <h2 className="text-fg text-3xl leading-tight font-semibold">Still have a question?</h2>
          <p className="text-fg-soft mt-2 max-w-lg text-sm leading-6 sm:text-base sm:leading-7">
            Ask about setting up your studio, how a feature works or which plan fits, and we&apos;ll get back
            to you.
          </p>
        </div>
        <Link href={CTA.talk.href} className={cn(ctaSecondary, "shrink-0")}>
          {CTA.talk.label}
        </Link>
      </div>
    </GlassPanel>
  );
}
