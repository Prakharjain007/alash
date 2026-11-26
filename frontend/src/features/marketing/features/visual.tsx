import { BrowserFrame, PhoneFrame } from "@/components/marketing/frames";
import { SCREENS } from "@/features/marketing/site";

import type { Visual } from "./content";
import { DrawnScreenView } from "./drawn";

/** A product visual: a real app screenshot, or a drawn screen for photo-led views. */
export function isPhone(v: Visual) {
  return v.kind === "screen" ? SCREENS[v.screen].device === "phone" : v.device === "phone";
}

export function VisualView({ visual }: { visual: Visual }) {
  if (visual.kind === "screen") {
    return isPhone(visual) ? <PhoneFrame screen={visual.screen} /> : <BrowserFrame screen={visual.screen} />;
  }
  return visual.device === "phone" ? (
    <PhoneFrame>
      <DrawnScreenView drawn={visual.drawn} />
    </PhoneFrame>
  ) : (
    <BrowserFrame>
      <DrawnScreenView drawn={visual.drawn} />
    </BrowserFrame>
  );
}
