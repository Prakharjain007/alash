import type { Metadata } from "next";
import { Cormorant_Garamond, Inter } from "next/font/google";

import { Providers } from "@/components/providers";
import { PRODUCT_NAME } from "@/lib/brand";

import "./globals.css";

/* Alash type: Inter for operational UI, Cormorant Garamond for editorial titles and figures. */
const inter = Inter({ variable: "--font-inter", subsets: ["latin"], display: "swap" });
const cormorant = Cormorant_Garamond({
  variable: "--font-cormorant",
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: PRODUCT_NAME, template: `%s | ${PRODUCT_NAME}` },
  description: "Bookings, crew, billing and photo delivery for wedding studios.",
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en-IN" className={`${inter.variable} ${cormorant.variable} h-full antialiased`}>
      <body className="min-h-full">
        <a
          href="#main"
          className="focus:bg-surface sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded-md focus:px-3 focus:py-2"
        >
          Skip to content
        </a>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
