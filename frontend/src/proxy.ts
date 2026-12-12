import { NextResponse, type NextRequest } from "next/server";

import { contentSecurityPolicy, newNonce } from "@/lib/csp";

// Signed-in areas: visitors without a session cookie go to sign in first.
const SIGNED_IN = [
  "/dashboard",
  "/today",
  "/bookings",
  "/billing",
  "/tasks",
  "/deliverables",
  "/invitations",
  "/leads",
  "/admin",
  "/calendar",
  "/clients",
  "/crew",
  "/team",
  "/settings",
  "/onboarding",
];

/**
 * Runs before every page:
 * 1. Sends a fresh Content Security Policy with a per-request nonce. Next.js reads the nonce from
 *    the request's CSP header and puts it on its own script tags (pages are rendered per request,
 *    see the root layout).
 * 2. Optimistic sign-in check: visitors without a session cookie go to sign in before the page
 *    renders. Real authentication and authorization happen in FastAPI on every request (ADR 0004).
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const protectedPath = SIGNED_IN.some((p) => pathname === p || pathname.startsWith(`${p}/`));
  if (protectedPath && !request.cookies.has("sid")) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.search = `?next=${encodeURIComponent(pathname + search)}`;
    return NextResponse.redirect(url);
  }
  const embeddable = /^\/p\/[^/]+\/embed\/?$/.test(pathname);
  const csp = contentSecurityPolicy(newNonce(), undefined, embeddable);
  const headers = new Headers(request.headers);
  headers.set("Content-Security-Policy", csp);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

export const config = {
  // Pages only: not the API (FastAPI sends its own headers), build assets, images or prefetches.
  matcher: [
    {
      source:
        "/((?!api/|_next/static|_next/image|favicon.ico|mediapipe/|.*\\.(?:png|jpg|svg|ico|webp|wasm|txt)$).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
