"use client"

import { Button as ButtonPrimitive } from "@base-ui/react/button"
import { Check, Loader2 } from "lucide-react"
import { useEffect, useRef, useState, type ReactNode } from "react"
import { type VariantProps } from "class-variance-authority"
import { buttonVariants, buttonVariantsBase } from "./button-variants"
import { cn } from "@/lib/utils"
import { Tooltip, TooltipContent, TooltipTrigger } from "./tooltip"


/** A mutation's status (TanStack `status`) or a form's: drives the spinner and the tick. */
type ButtonState = "idle" | "pending" | "success" | "error"

/**
 * Shows a spinner while `state` is "pending" and a tick for 1.6s once it turns "success"; the label
 * stays in place (invisible) so the button keeps its size. Error shows nothing here: the toast says it.
 */
function useButtonFeedback(state: ButtonState | undefined) {
  const [done, setDone] = useState(false)
  const previous = useRef(state)
  useEffect(() => {
    const was = previous.current
    previous.current = state
    if (was !== "pending" || state !== "success") return
    setDone(true)
    const timer = setTimeout(() => setDone(false), 1600)
    return () => clearTimeout(timer)
  }, [state])
  return state === "pending" ? "pending" : done ? "done" : null
}

function Button({
  className,
  variant = "default",
  size = "default",
  state,
  children,
  disabled,
  tooltip,
  ...props
}: ButtonPrimitive.Props &
  VariantProps<typeof buttonVariantsBase> & {
    state?: ButtonState
    /**
     * Hover help: what the button does or how to use it. Icon-only buttons show their aria-label
     * by default; pass false to turn that off.
     */
    tooltip?: ReactNode | false
  }) {
  const feedback = useButtonFeedback(state)
  const label = props["aria-label"]
  const tip =
    tooltip === false
      ? null
      : (tooltip ??
        (String(size).startsWith("icon") && typeof label === "string" && !props.title ? label : null))
  const button = (
    <ButtonPrimitive
      data-slot="button"
      data-variant={variant}
      data-feedback={feedback ?? undefined}
      aria-busy={feedback === "pending" || undefined}
      disabled={disabled || feedback === "pending"}
      className={cn(buttonVariantsBase({ variant, size, className }), feedback && "relative")}
      {...props}
    >
      {feedback ? (
        <>
          <span className="inline-flex items-center gap-[inherit] opacity-0">{children}</span>
          <span
            className="absolute inset-0 flex items-center justify-center gap-1.5 animate-in fade-in-0 zoom-in-75 duration-200"
            aria-hidden
          >
            {feedback === "pending" ? (
              <Loader2 className="animate-spin" />
            ) : (
              <Check strokeWidth={2.75} />
            )}
          </span>
        </>
      ) : (
        children
      )}
    </ButtonPrimitive>
  )
  if (!tip) return button
  return (
    <Tooltip>
      <TooltipTrigger render={button} />
      <TooltipContent>{tip}</TooltipContent>
    </Tooltip>
  )
}


export { Button, buttonVariants }
