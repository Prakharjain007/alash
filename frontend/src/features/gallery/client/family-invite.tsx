"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, Share2, UserPlus } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { PhoneInput } from "@/components/shared/phone-input";
import { FieldError } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { optionalMobile } from "@/lib/phone";
import { cn } from "@/lib/utils";

import { TAP } from "./shared";

const schema = z.object({
  name: z.string().trim().min(1, "Enter their name").max(120),
  phone: optionalMobile,
});

function whatsappText(name: string, title: string, link: string) {
  return `Hi ${name}, help us pick photos for ${title}. Your own link: ${link}`;
}

/**
 * The couple adds parents or siblings as selectors from their own link. Each person gets a
 * personal link; the couple sees everyone's picks in the merge view the studio already has.
 */
export function FamilyInvite({
  code,
  title,
  canAdd,
  className,
}: {
  code: string;
  title: string;
  /** False once selection has closed: the list still shows, adding doesn't. */
  canAdd: boolean;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const qc = useQueryClient();
  const key = ["g", code, "family"];
  const family = useQuery({
    queryKey: key,
    enabled: open,
    queryFn: () => call(api.GET("/api/v1/g/{code}/family", { params: { path: { code } } })),
  });
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", phone: "" },
  });
  const onSubmit = form.handleSubmit(async (v) => {
    try {
      const list = await call(
        api.POST("/api/v1/g/{code}/family", {
          params: { path: { code } },
          body: { name: v.name, phone: v.phone || null },
        }),
      );
      qc.setQueryData(key, list);
      toast.success(`${v.name} can now pick photos. Send them their link.`);
      form.reset();
    } catch (e) {
      toast.error(
        e instanceof ApiError
          ? (Object.values(e.fieldErrors())[0] ?? e.message)
          : "Couldn't add them. Try again.",
      );
    }
  });

  async function copy(m: S["FamilyMember"]) {
    try {
      await navigator.clipboard.writeText(m.link);
      toast.success(`Copied ${m.name}'s link`);
    } catch {
      toast.error("Couldn't copy. Long-press the link to copy it.");
    }
  }

  return (
    <>
      <Button variant="outline" className={cn(TAP, "gap-2", className)} onClick={() => setOpen(true)}>
        <UserPlus className="size-4" aria-hidden /> Invite family
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Pick photos together</DialogTitle>
            <DialogDescription>
              Each person gets their own link and picks on their own. You see everyone&apos;s picks on the
              photos.
            </DialogDescription>
          </DialogHeader>
          {family.data && family.data.length > 0 ? (
            <ul className="divide-line divide-y rounded-lg border" aria-label="Family picking with you">
              {family.data.map((m) => (
                <li key={m.id} className="flex items-center justify-between gap-3 px-3 py-2.5">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">{m.name}</p>
                    <p className="text-caption text-ink-soft tabular-nums">
                      {m.submitted ? "Finished" : `${m.picked} picked`}
                    </p>
                  </div>
                  <div className="flex shrink-0 gap-1">
                    <Button
                      variant="ghost"
                      size="icon"
                      className="size-11"
                      aria-label={`Copy ${m.name}'s link`}
                      onClick={() => void copy(m)}
                    >
                      <Copy className="size-4" aria-hidden />
                    </Button>
                    <a
                      className="hover:bg-surface-sunken inline-flex size-11 items-center justify-center rounded-lg"
                      aria-label={`Send ${m.name}'s link on WhatsApp`}
                      href={`https://wa.me/?text=${encodeURIComponent(whatsappText(m.name, title, m.link))}`}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <Share2 className="size-4" aria-hidden />
                    </a>
                  </div>
                </li>
              ))}
            </ul>
          ) : family.isPending ? (
            <p className="text-ink-soft text-sm">Loading…</p>
          ) : null}
          {canAdd ? (
            <form onSubmit={onSubmit} noValidate className="space-y-4">
              <div>
                <Label htmlFor="fam-name">Name</Label>
                <Input id="fam-name" className="h-11" placeholder="e.g. Mummy" {...form.register("name")} />
                <FieldError message={form.formState.errors.name?.message} />
              </div>
              <div>
                <Label htmlFor="fam-phone">Mobile (optional)</Label>
                <PhoneInput id="fam-phone" {...form.register("phone")} />
                <FieldError message={form.formState.errors.phone?.message} />
              </div>
              <Button type="submit" className={cn(TAP, "w-full")} disabled={form.formState.isSubmitting}>
                {form.formState.isSubmitting ? "Adding…" : "Add to selection"}
              </Button>
            </form>
          ) : (
            <p className="text-ink-soft text-sm">Selection is closed, so nobody new can be added.</p>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
