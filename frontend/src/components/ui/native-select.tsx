import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

/** Native <select>: accessible, keyboard-friendly and uses the phone's own picker. */
export function NativeSelect({ className, ...props }: ComponentProps<"select">) {
  return <select className={cn("native-select", className)} {...props} />;
}
