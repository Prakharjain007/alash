"use client";

import { Sparkles } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";

type Kind = S["ExtractIn"]["kind"];
const ACCEPT = ["image/jpeg", "image/png", "image/webp"] as const;
type ImageType = (typeof ACCEPT)[number];

const WHAT: Record<Kind, { title: string; hint: string }> = {
  client: { title: "Fill from a chat", hint: "Paste the WhatsApp chat or add a screenshot of it." },
  expense: { title: "Fill from a bill", hint: "Add a photo of the bill or paste its text." },
  payment: { title: "Fill from a payment", hint: "Add the UPI or bank screenshot, or paste the message." },
  services: { title: "Fill from a rate card", hint: "Add a photo of your rate card or paste it." },
};

function toBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",", 2)[1] ?? "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

/**
 * "Fill with AI": a screenshot or pasted text becomes a draft that fills the form; the studio checks it
 * before saving. Unclear values come back as questions, shown as a toast.
 */
export function AiFillButton({
  kind,
  onDraft,
  label = "Fill with AI",
  submitLabel = "Fill the form",
  open: openProp,
  onOpenChange,
}: {
  kind: Kind;
  onDraft: (draft: S["Extraction"]) => void;
  label?: string;
  submitLabel?: string;
  /** Controlled from outside (e.g. an attachment menu); the built-in trigger button is then left out. */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}) {
  const [openState, setOpenState] = useState(false);
  const controlled = openProp !== undefined;
  const open = controlled ? openProp : openState;
  const setOpen = (next: boolean) => (controlled ? onOpenChange?.(next) : setOpenState(next));
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);

  async function read() {
    setBusy(true);
    try {
      const image = file ? await toBase64(file) : null;
      const draft = await call(
        api.POST("/api/v1/ai/extract", {
          body: {
            kind,
            text: text.trim() || null,
            image_base64: image,
            image_type: file ? (file.type as ImageType) : null,
          },
        }),
      );
      onDraft(draft);
      setOpen(false);
      setText("");
      setFile(null);
      const questions = draft.questions ?? [];
      if (questions.length) toast.message("Check these", { description: questions.join(" ") });
      else toast.success("Filled in. Check the details before saving.");
    } catch (e) {
      if (e instanceof ApiError && e.code === "ai_off") toast.error("Fill with AI isn't turned on.");
      else showError(e, "Couldn't read that. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {controlled ? null : (
        <Button type="button" variant="ghost" size="sm" onClick={() => setOpen(true)}>
          <Sparkles data-icon="inline-start" aria-hidden /> {label}
        </Button>
      )}
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>{WHAT[kind].title}</DialogTitle>
            <DialogDescription>
              {WHAT[kind].hint} It&apos;s read by Claude (Anthropic) to fill the form and isn&apos;t kept.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor={`ai-${kind}-file`}>Screenshot or photo</Label>
              <input
                id={`ai-${kind}-file`}
                type="file"
                accept={ACCEPT.join(",")}
                className="text-ink-soft block w-full text-sm"
                onChange={(e) => {
                  const f = e.target.files?.[0] ?? null;
                  if (f && f.size > 5 * 1024 * 1024) {
                    toast.error("Images must be under 5 MB.");
                    e.target.value = "";
                    return;
                  }
                  setFile(f);
                }}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor={`ai-${kind}-text`}>Or paste text</Label>
              <Textarea
                id={`ai-${kind}-text`}
                rows={5}
                maxLength={8000}
                value={text}
                onChange={(e) => setText(e.target.value)}
              />
            </div>
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="button" disabled={busy || (!text.trim() && !file)} onClick={read}>
              {busy ? "Reading…" : submitLabel}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
