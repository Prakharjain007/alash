import type { Metadata } from "next";
import { Cormorant_Garamond, Inter, Playfair_Display } from "next/font/google";
import { headers } from "next/headers";

import { Providers } from "@/components/providers";
import { PRODUCT_NAME } from "@/lib/brand";

import "./globals.css";

/* Studio Slate type: Inter for operational UI, Cormorant Garamond for editorial titles and figures. */
const inter = Inter({ variable: "--font-inter", subsets: ["latin"], display: "swap" });
const cormorant = Cormorant_Garamond({
  variable: "--font-cormorant",
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  display: "swap",
});
/* Stat card figures only (2026-12-15): a high-contrast serif with full-height numerals. */
const playfair = Playfair_Display({
  variable: "--font-playfair",
  subsets: ["latin"],
  weight: ["600"],
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: PRODUCT_NAME, template: `%s | ${PRODUCT_NAME}` },
  description: "Bookings, crew, billing and photo delivery for wedding studios.",
  robots: { index: false, follow: false },
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  // Reading the request makes every page render per request, so each response gets the fresh CSP
  // nonce from src/proxy.ts on its script tags (a page built ahead of time would have none).
  const csp = (await headers()).get("content-security-policy") ?? "";
  const nonce = /'nonce-([^']+)'/.exec(csp)?.[1];
  return (
    // suppressHydrationWarning: the theme script sets the .dark class on <html> before React loads.
    <html
      lang="en-IN"
      className={`${inter.variable} ${cormorant.variable} ${playfair.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <body className="min-h-full">
        <a
          href="#main"
          className="focus:bg-surface sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded-md focus:px-3 focus:py-2"
        >
          Skip to content
        </a>
        <Providers nonce={nonce}>{children}</Providers>
      </body>
    </html>
  );
}
