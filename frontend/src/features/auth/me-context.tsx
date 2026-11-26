"use client";

import { createContext, useContext, type ReactNode } from "react";

import type { components } from "@/lib/api/schema";
import { RegionProvider } from "@/lib/region";

export type Me = components["schemas"]["MeOut"];
export type Capability =
  | "studio.manage"
  | "team.manage"
  | "clients.read"
  | "clients.write"
  | "crew.read"
  | "crew.write"
  | "bookings.read_all"
  | "bookings.read_assigned"
  | "bookings.write"
  | "finance.read"
  | "billing.manage"
  | "media.manage"
  | "media.upload";

const MeContext = createContext<Me | null>(null);

export function MeProvider({ me, children }: { me: Me; children: ReactNode }) {
  return (
    <MeContext.Provider value={me}>
      <RegionProvider country={me.active_studio?.country} timeZone={me.active_studio?.timezone}>
        {children}
      </RegionProvider>
    </MeContext.Provider>
  );
}

export function useMe(): Me {
  const me = useContext(MeContext);
  if (!me) throw new Error("useMe must be used inside the signed-in area");
  return me;
}

/** UI-only hint: hides actions the backend would refuse. The backend still enforces every rule. */
export function useCan(): (capability: Capability) => boolean {
  const me = useMe();
  const caps = new Set(me.active_studio?.capabilities ?? []);
  return (capability) => caps.has(capability);
}
