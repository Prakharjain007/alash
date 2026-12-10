import { mergeProps } from "@base-ui/react/merge-props"
import { useRender } from "@base-ui/react/use-render"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"

const badgeVariants = cva(
  "group/badge inline-flex h-6 w-fit shrink-0 items-center justify-center gap-1.5 overflow-hidden rounded-full border border-transparent px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap transition-all focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 aria-invalid:border-destructive aria-invalid:ring-destructive/20 dark:aria-invalid:ring-destructive/40 [&>svg]:pointer-events-none [&>svg]:size-3!",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground [a]:hover:bg-primary/80",
        secondary:
          "bg-secondary text-secondary-foreground [a]:hover:bg-secondary/80",
        destructive:
          "bg-destructive/10 text-destructive focus-visible:ring-destructive/20 dark:bg-destructive/20 dark:focus-visible:ring-destructive/40 [a]:hover:bg-destructive/20",
        outline:
          "border-border text-foreground [a]:hover:bg-muted [a]:hover:text-muted-foreground",
        ghost:
          "hover:bg-muted hover:text-muted-foreground dark:hover:bg-muted/50",
        link: "text-primary underline-offset-4 hover:underline",
        success: "bg-success-subtle text-success border-success/25 before:size-1.5 before:shrink-0 before:rounded-full before:bg-current before:content-['']",
        warning: "bg-warning-subtle text-warning border-warning/25 before:size-1.5 before:shrink-0 before:rounded-full before:bg-current before:content-['']",
        danger: "bg-danger-subtle text-danger border-danger/25 before:size-1.5 before:shrink-0 before:rounded-full before:bg-current before:content-['']",
        info: "bg-info-subtle text-info border-info/25 before:size-1.5 before:shrink-0 before:rounded-full before:bg-current before:content-['']",
        brand: "bg-rani-subtle text-rani-deep border-rani/20 before:size-1.5 before:shrink-0 before:rounded-full before:bg-current before:content-['']",
        peacock: "bg-peacock-subtle text-peacock border-peacock/20 before:size-1.5 before:shrink-0 before:rounded-full before:bg-current before:content-['']",
        neutral: "bg-surface-sunken text-ink-soft border-line before:size-1.5 before:shrink-0 before:rounded-full before:bg-current before:content-['']",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

function Badge({
  className,
  variant = "default",
  render,
  ...props
}: useRender.ComponentProps<"span"> & VariantProps<typeof badgeVariants>) {
  return useRender({
    defaultTagName: "span",
    props: mergeProps<"span">(
      {
        className: cn(badgeVariants({ variant }), className),
      },
      props
    ),
    render,
    state: {
      slot: "badge",
      variant,
    },
  })
}

export { Badge, badgeVariants }
