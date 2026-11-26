import type { HTMLAttributes } from "react";

import { cn } from "@/lib/utils";

/** A larger quiet glass panel for bands and notices (server-rendered). */
export function GlassPanel({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("glass rounded-3xl", className)} {...props} />;
}
