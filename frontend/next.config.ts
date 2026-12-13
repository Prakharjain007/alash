import type { NextConfig } from "next";

// The browser always calls /api/* on this origin; Next.js forwards it to FastAPI (ADR 0004).
const backend = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

// The Content Security Policy is set per request, with a nonce, in src/proxy.ts.
const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(self), geolocation=()" },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  devIndicators: { position: "bottom-left" },
  // Opening the dev server from a phone on the same Wi-Fi: DEV_ORIGINS=192.168.1.7 (see launch.json "web-lan").
  allowedDevOrigins: process.env.DEV_ORIGINS?.split(",").filter(Boolean),
  experimental: { proxyTimeout: 100_000 },
  turbopack: {
    rules: { "*.css": { loaders: ["@tailwindcss/turbopack"] } },
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
  async redirects() {
    // Local sign-in and the registered Google callback share localhost cookies.
    return process.env.NODE_ENV === "development" && !process.env.FRONTEND_URL
      ? [{
          source: "/:path*",
          has: [{ type: "header", key: "host", value: "127\\.0\\.0\\.1:3000" }],
          destination: "http://localhost:3000/:path*",
          permanent: false,
        }]
      : [];
  },
  async headers() {
    return [
      { source: "/:path*", headers: securityHeaders },
      // Framing: nowhere, except the studio's enquiry form, which its own website embeds (the CSP
      // frame-ancestors in src/proxy.ts says the same for browsers that read it).
      { source: "/:path((?!p/[^/]+/embed/?$).*)", headers: [{ key: "X-Frame-Options", value: "DENY" }] },
      // Guest selfie search is the only feature that uses the camera, so only the guest pages
      // allow it (for this site only). This later rule overrides the site-wide camera=() above.
      {
        source: "/guest/:path*",
        headers: [{ key: "Permissions-Policy", value: "camera=(self), microphone=(), geolocation=()" }],
      },
    ];
  },
};

export default nextConfig;
