"use client";

import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ThemeProvider } from "next-themes";
import { useState, type ReactNode } from "react";

import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { ApiError } from "@/lib/api/errors";

// Client and guest pages have no studio session; a 401 there is handled by the page itself.
const PUBLIC_PAGES = /^\/(g|guest|p)(\/|$)/;

function redirectOnExpiredSession(error: unknown) {
  if (
    error instanceof ApiError &&
    error.status === 401 &&
    typeof window !== "undefined" &&
    !PUBLIC_PAGES.test(window.location.pathname)
  ) {
    const next = encodeURIComponent(window.location.pathname + window.location.search);
    // A full reload is deliberate: it drops every cached query that belonged to the old session.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign(`/login?next=${next}`);
  }
}

export function Providers({ children, nonce }: { children: ReactNode; nonce?: string }) {
  const [client] = useState(() => {
    const onError = (error: unknown) => {
      redirectOnExpiredSession(error);
      // Billing relocked after 15 idle minutes: refresh the lock state so the passcode form shows.
      if (error instanceof ApiError && error.code === "billing_locked") {
        void queryClient.invalidateQueries({ queryKey: ["billing", "lock"] });
      }
    };
    const queryClient: QueryClient = new QueryClient({
      queryCache: new QueryCache({ onError }),
      mutationCache: new MutationCache({ onError }),
      defaultOptions: {
        queries: {
          staleTime: 30_000,
          refetchOnWindowFocus: false,
          // Retry only transient failures; 4xx answers won't change on retry.
          retry: (count, error) =>
            count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
        },
      },
    });
    return queryClient;
  });
  return (
    // Light unless the person picks dark (theme toggle in the sidebar); remembered in localStorage.
    <ThemeProvider
      attribute="class"
      defaultTheme="light"
      enableSystem={false}
      disableTransitionOnChange
      nonce={nonce}
    >
      <QueryClientProvider client={client}>
        {/* Hover help waits a moment, then neighbouring tips open at once while the pointer moves. */}
        <TooltipProvider delay={450} closeDelay={0}>
          {children}
        </TooltipProvider>
        {/* Raised above the sticky action bars (booking wizard, billing dialogs) so a toast never covers a primary button. */}
        <Toaster
          position="bottom-right"
          offset={{ bottom: "5.5rem", right: "1.5rem" }}
          mobileOffset={{ bottom: "5.5rem" }}
          richColors
          expand
          visibleToasts={4}
          gap={10}
          closeButton
        />
      </QueryClientProvider>
    </ThemeProvider>
  );
}
