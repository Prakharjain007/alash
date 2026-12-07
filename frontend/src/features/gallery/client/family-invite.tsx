"use client";

import { UserPlus } from "lucide-react";
import dynamic from "next/dynamic";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

import { TAP } from "./shared";

const FamilyInviteDialog = dynamic(() => import("./family-invite-dialog").then((m) => m.FamilyInviteDialog), {
  ssr: false,
});
const preload = () => void import("./family-invite-dialog");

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
  // Mounted from the first open on, so closing keeps its exit animation.
  const [wanted, setWanted] = useState(false);
  return (
    <>
      <Button
        variant="outline"
        className={cn(TAP, "gap-2", className)}
        onPointerEnter={preload}
        onFocus={preload}
        onClick={() => {
          setWanted(true);
          setOpen(true);
        }}
      >
        <UserPlus className="size-4" aria-hidden /> Invite family
      </Button>
      {wanted ? (
        <FamilyInviteDialog code={code} title={title} canAdd={canAdd} open={open} onOpenChange={setOpen} />
      ) : null}
    </>
  );
}
