import type { HTMLAttributes } from "react";

import { cn } from "@/lib/utils";

/** A quiet glass card: a faint fill and a hairline border over the canvas background. */
export function GlassCard({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("glass rounded-2xl", className)} {...props} />;
}

export { GlassIcon, type GlassTone } from "./glass-icon";
