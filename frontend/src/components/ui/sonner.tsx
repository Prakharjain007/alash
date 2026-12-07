"use client"

import { useTheme } from "next-themes"
import { Toaster as Sonner, type ToasterProps } from "sonner"
import { CircleCheckIcon, InfoIcon, TriangleAlertIcon, OctagonXIcon, Loader2Icon } from "lucide-react"

const Toaster = ({ ...props }: ToasterProps) => {
  const { theme = "system" } = useTheme()

  return (
    <Sonner
      theme={theme as ToasterProps["theme"]}
      className="toaster group"
      icons={{
        success: (
          <CircleCheckIcon className="size-4" />
        ),
        info: (
          <InfoIcon className="size-4" />
        ),
        warning: (
          <TriangleAlertIcon className="size-4" />
        ),
        error: (
          <OctagonXIcon className="size-4" />
        ),
        loading: (
          <Loader2Icon className="size-4 animate-spin" />
        ),
      }}
      style={
        {
          // Status toasts wear their status colours (text ≥ 5.2:1 on each subtle fill).
          "--normal-bg": "var(--popover)",
          "--normal-text": "var(--popover-foreground)",
          "--normal-border": "var(--border)",
          "--success-bg": "var(--color-success-subtle)",
          "--success-text": "var(--color-success)",
          "--success-border": "color-mix(in oklab, var(--color-success) 30%, transparent)",
          "--error-bg": "var(--color-danger-subtle)",
          "--error-text": "var(--color-danger)",
          "--error-border": "color-mix(in oklab, var(--color-danger) 30%, transparent)",
          "--warning-bg": "var(--color-warning-subtle)",
          "--warning-text": "var(--color-warning)",
          "--warning-border": "color-mix(in oklab, var(--color-warning) 30%, transparent)",
          "--info-bg": "var(--color-info-subtle)",
          "--info-text": "var(--color-info)",
          "--info-border": "color-mix(in oklab, var(--color-info) 30%, transparent)",
          "--border-radius": "var(--radius-xl)",
        } as React.CSSProperties
      }
      toastOptions={{
        classNames: {
          toast: "cn-toast !shadow-overlay font-medium",
        },
      }}
      {...props}
    />
  )
}

export { Toaster }
