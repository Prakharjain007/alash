import { NextResponse, type NextRequest } from "next/server";

/**
 * Optimistic check only: sends visitors without a session cookie to sign in before rendering.
 * Real authentication and authorization happen in FastAPI on every request (ADR 0004).
 */
export function proxy(request: NextRequest) {
  if (request.cookies.has("sid")) return NextResponse.next();
  const url = request.nextUrl.clone();
  url.pathname = "/login";
  url.search = `?next=${encodeURIComponent(request.nextUrl.pathname + request.nextUrl.search)}`;
  return NextResponse.redirect(url);
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/today/:path*",
    "/bookings/:path*",
    "/billing/:path*",
    "/tasks/:path*",
    "/leads/:path*",
    "/admin/:path*",
    "/calendar/:path*",
    "/clients/:path*",
    "/crew/:path*",
    "/team/:path*",
    "/settings/:path*",
    "/onboarding/:path*",
  ],
};
