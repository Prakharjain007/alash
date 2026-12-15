"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { PageHeader, Panel } from "@/components/layout/page";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useCan } from "@/features/auth/me-context";
import { WhatsAppNumber } from "@/features/studio/whatsapp-number";
import { useStudio } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import {
  DEFAULT_TEMPLATES,
  TAG_HELP,
  TEMPLATES,
  fillTemplate,
  type TemplateKey,
  type TemplateTag,
} from "@/lib/message-templates";

/** Sample values for the preview, so the studio sees how a filled message reads. */
const SAMPLE: Record<TemplateTag, string> = {
  name: "Priya",
  studio: "Your studio",
  booking: "Priya and Arjun's wedding",
  functions: "- Haldi: 12 Feb 2027, 10:00 am, Home\n- Wedding: 14 Feb 2027, 7:00 pm, Palace Grounds",
  date: "12 Feb 2027",
  venue: "Palace Grounds",
  total: "₹2,50,000",
  received: "₹50,000",
  balance: "₹2,00,000",
  instalment: "Before the wedding",
  due: "5 Feb 2027",
  upi: "upi://pay?pa=yourstudio@okhdfcbank&am=100000.00",
  link: "https://studioslate.in/g/abc123",
  code: "PA2027",
  deadline: "28 Feb 2027",
  picks: "300",
  contact: "Rohan (brother), +91 98765 43210",
};

function TemplateEditor({
  item,
  saved,
  disabled,
  onSave,
}: {
  item: (typeof TEMPLATES)[number];
  saved: string | undefined;
  disabled: boolean;
  onSave: (key: TemplateKey, text: string | null) => Promise<void>;
}) {
  const current = saved || DEFAULT_TEMPLATES[item.key];
  const [text, setText] = useState(current);
  const [busy, setBusy] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);
  const id = `template-${item.key}`;
  const dirty = text.trim() !== current.trim();

  const insert = (tag: TemplateTag) => {
    const el = box.current;
    const token = `{${tag}}`;
    if (!el) return setText((t) => t + token);
    const start = el.selectionStart ?? text.length;
    const end = el.selectionEnd ?? start;
    const next = text.slice(0, start) + token + text.slice(end);
    setText(next);
    requestAnimationFrame(() => {
      el.focus();
      el.setSelectionRange(start + token.length, start + token.length);
    });
  };

  const save = async (value: string | null) => {
    setBusy(true);
    try {
      await onSave(item.key, value);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Panel className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-subsection text-ink font-semibold">{item.title}</h2>
          <p className="text-ink-soft text-caption">{item.when}</p>
        </div>
        {saved ? <Badge variant="secondary">Your wording</Badge> : <Badge variant="outline">Default</Badge>}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor={id}>Message</Label>
          <Textarea
            id={id}
            ref={box}
            rows={8}
            maxLength={1500}
            value={text}
            disabled={disabled}
            onChange={(e) => setText(e.target.value)}
          />
          <div className="flex flex-wrap gap-1.5" aria-label={`Insert a detail into ${item.title}`}>
            {item.tags.map((tag) => (
              <Button
                key={tag}
                type="button"
                size="sm"
                variant="outline"
                disabled={disabled}
                title={TAG_HELP[tag]}
                onClick={() => insert(tag)}
              >
                {`{${tag}}`}
              </Button>
            ))}
          </div>
          <p className="text-ink-muted text-caption">
            A line whose detail is empty (no balance yet, no pick limit) is left out of the message.
          </p>
        </div>
        <div className="space-y-2">
          <p className="text-ink text-sm font-medium" id={`${id}-preview`}>
            Preview
          </p>
          <pre
            aria-labelledby={`${id}-preview`}
            className="bg-surface-sunken text-ink min-h-40 rounded-lg p-4 font-sans text-sm whitespace-pre-wrap"
          >
            {fillTemplate(text, SAMPLE)}
          </pre>
        </div>
      </div>
      {disabled ? null : (
        <div className="flex flex-wrap justify-end gap-2">
          {saved ? (
            <Button type="button" variant="ghost" disabled={busy} onClick={() => save(null)}>
              Use the default
            </Button>
          ) : null}
          <Button
            type="button"
            variant="outline"
            disabled={busy || !dirty || !text.trim()}
            onClick={() => save(text.trim())}
          >
            Save wording
          </Button>
        </div>
      )}
    </Panel>
  );
}

/** Settings: the studio's own wording for the WhatsApp messages the app drafts. */
export default function MessagesPage() {
  const studio = useStudio();
  const qc = useQueryClient();
  const can = useCan();
  const readOnly = !can("studio.manage");

  const onSave = async (key: TemplateKey, text: string | null) => {
    const next: Record<string, string> = { ...(studio.data?.message_templates ?? {}) };
    if (text === null) delete next[key];
    else next[key] = text;
    try {
      await call(api.PATCH("/api/v1/studios/current", { body: { message_templates: next } }));
      await qc.invalidateQueries({ queryKey: ["studio"] });
      toast.success(text === null ? "Back to the default wording" : "Wording saved");
    } catch {
      toast.error("Couldn't save the wording. Try again.");
    }
  };

  return (
    <div className="space-y-section">
      <PageHeader
        title="Message wording"
        description="Your wording for the WhatsApp messages Studio Slate drafts. You can still edit each message before sending."
      />
      {studio.isPending ? (
        <RowsSkeleton />
      ) : studio.isError ? (
        <ErrorState error={studio.error} onRetry={() => studio.refetch()} />
      ) : (
        <div className="space-y-6">
          {readOnly ? null : <WhatsAppNumber />}
          {TEMPLATES.map((item) => (
            <TemplateEditor
              key={`${item.key}:${studio.data.message_templates?.[item.key] ?? ""}`}
              item={item}
              saved={studio.data.message_templates?.[item.key]}
              disabled={readOnly}
              onSave={onSave}
            />
          ))}
        </div>
      )}
    </div>
  );
}
