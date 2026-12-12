import type { Viewport } from "next";
import type { ReactNode } from "react";

export const viewport: Viewport = { interactiveWidget: "resizes-content", viewportFit: "cover" };

export default function AssistantLayout({ children }: { children: ReactNode }) {
  return children;
}
