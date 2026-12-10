"use client"

import { Toaster as Sonner, type ToasterProps } from "sonner"
import { CircleCheckIcon, InfoIcon, TriangleAlertIcon, OctagonXIcon, Loader2Icon } from "lucide-react"

const EDGE = "color-mix(in oklab, var(--color-paper) 14%, transparent)"

/**
 * Dark espresso toasts on the light workspace (owner request 2026-12-11): paper text on ink (14.7:1).
 * The status shows in the icon (its pale tint, ≥ 9:1 on ink) and a status-coloured left edge.
 */
const Toaster = ({ ...props }: ToasterProps) => {
  return (
    <Sonner
      theme="dark"
      className="toaster group"
      icons={{
        success: <CircleCheckIcon className="text-success-subtle size-4" />,
        info: <InfoIcon className="text-info-subtle size-4" />,
        warning: <TriangleAlertIcon className="text-warning-subtle size-4" />,
        error: <OctagonXIcon className="text-danger-subtle size-4" />,
        loading: <Loader2Icon className="text-paper size-4 animate-spin" />,
      }}
      style={
        {
          "--normal-bg": "var(--color-ink)",
          "--normal-text": "var(--color-paper)",
          "--normal-border": EDGE,
          "--success-bg": "var(--color-ink)",
          "--success-text": "var(--color-paper)",
          "--success-border": EDGE,
          "--error-bg": "var(--color-ink)",
          "--error-text": "var(--color-paper)",
          "--error-border": EDGE,
          "--warning-bg": "var(--color-ink)",
          "--warning-text": "var(--color-paper)",
          "--warning-border": EDGE,
          "--info-bg": "var(--color-ink)",
          "--info-text": "var(--color-paper)",
          "--info-border": EDGE,
          "--border-radius": "var(--radius-xl)",
        } as React.CSSProperties
      }
      toastOptions={{
        classNames: {
          toast: "cn-toast toast-dark !shadow-overlay font-medium",
          description: "!text-paper/80",
          closeButton: "!bg-ink !text-paper !border-paper/25 hover:!bg-oxblood",
          actionButton: "!bg-paper !text-ink",
          cancelButton: "!bg-paper/15 !text-paper",
          success: "toast-edge-success",
          error: "toast-edge-danger",
          warning: "toast-edge-warning",
          info: "toast-edge-info",
        },
      }}
      {...props}
    />
  )
}

export { Toaster }
