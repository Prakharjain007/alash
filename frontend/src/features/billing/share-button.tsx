"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { CopyButton } from "@/components/shared/copy-button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { LimitMeter } from "@/features/subscription/plan-lock";
import { showError } from "@/lib/notify";
import { formatDate } from "@/lib/format";

import { billingKeys } from "./api";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

type DocType = S["ShareDocument"];

function ShareBody({
  type,
  id,
  title,
  phone,
}: {
  type: DocType;
  id: string;
  title: string;
  phone?: string | null;
}) {
  const qc = useQueryClient();
  const link = useQuery({
    queryKey: [...billingKeys.shares(type, id), "create"],
    queryFn: () =>
      call(api.POST("/api/v1/billing/shares", { body: { document_type: type, document_id: id } })),
    staleTime: 0,
  });
  const [revoking, setRevoking] = useState(false);

  async function revoke() {
    if (!link.data) return;
    setRevoking(true);
    try {
      await call(
        api.DELETE("/api/v1/billing/shares/{share_id}", { params: { path: { share_id: link.data.id } } }),
      );
      toast.success("Link withdrawn. Anyone opening it now sees an expired message.");
      await qc.invalidateQueries({ queryKey: billingKeys.shares(type, id) });
    } catch (e) {
      showError(e, "Couldn't withdraw the link.");
    } finally {
      setRevoking(false);
    }
  }

  if (link.isPending) return <p className="text-ink-soft text-sm">Creating link…</p>;
  if (link.isError) return <p className="text-danger text-sm">Couldn&apos;t create the link.</p>;
  const url = link.data.url;
  const message = `${title}: ${url}`;
  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        <Input readOnly value={url} aria-label="Share link" onFocus={(e) => e.target.select()} />
        <CopyButton text={url} icon={<Link2 className="size-4" />}>
          Copy
        </CopyButton>
      </div>
      <a
        className="text-success inline-flex items-center gap-1.5 text-sm hover:underline"
        href={`https://wa.me/${(phone ?? "").replace(/\D/g, "")}?text=${encodeURIComponent(message)}`}
        target="_blank"
        rel="noopener noreferrer"
      >
        <WhatsAppIcon className="size-4" aria-hidden /> Send on WhatsApp
      </a>
      <p className="text-ink-soft text-sm">
        Opened {link.data.open_count} {link.data.open_count === 1 ? "time" : "times"}
        {link.data.last_opened_at ? `, last on ${formatDate(link.data.last_opened_at)}` : ""}. Works without a
        login until {formatDate(link.data.expires_at)}.
      </p>
      {type === "quotation" ? (
        <>
          <p className="text-ink-soft text-sm">
            The family can read it and click Accept on the same page. You&apos;ll get an alert; you still mark
            the booking as booked yourself.
          </p>
          {/* Plans with a yearly web quote limit: past it, the link shows the PDF. */}
          <LimitMeter limit="web_quotes_per_year" />
        </>
      ) : null}
      {type === "order" ? (
        <p className="text-ink-soft text-sm">
          This is the family&apos;s booking page: schedule, payments and plan, your PDFs, deliverables and the
          gallery. They can tap &ldquo;I&apos;ve paid&rdquo; and you confirm it under Payment plan.
        </p>
      ) : null}
      <Button type="button" variant="outline" size="sm" disabled={revoking} onClick={revoke}>
        Withdraw link
      </Button>
    </div>
  );
}

type ShareProps = { type: DocType; id: string; title: string; phone?: string | null };

/** The share dialog on its own, for opening from a row menu. */
export function ShareDialog({
  open,
  onOpenChange,
  ...props
}: ShareProps & { open: boolean; onOpenChange: (open: boolean) => void }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Share {props.title}</DialogTitle>
          <DialogDescription>
            {props.type === "order"
              ? "The family can follow their booking here without signing in."
              : "The client can open this PDF without signing in."}
          </DialogDescription>
        </DialogHeader>
        {open ? <ShareBody {...props} /> : null}
      </DialogContent>
    </Dialog>
  );
}

export function ShareButton(props: ShareProps) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button type="button" variant="outline" onClick={() => setOpen(true)}>
        <Link2 className="size-4" aria-hidden /> Share link
      </Button>
      <ShareDialog {...props} open={open} onOpenChange={setOpen} />
    </>
  );
}
