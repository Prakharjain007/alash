import "server-only";

import createClient from "openapi-fetch";
import { cookies } from "next/headers";

import type { components, paths } from "./schema";

export type Me = components["schemas"]["MeOut"];

const backend = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

/** Server-side API client that forwards the visitor's cookies to FastAPI. */
async function serverApi() {
  const cookieHeader = (await cookies()).toString();
  return createClient<paths>({
    baseUrl: backend,
    headers: cookieHeader ? { cookie: cookieHeader } : {},
    cache: "no-store",
  });
}

/** The signed-in user, or null when there's no valid session. */
export async function getMe(): Promise<Me | null> {
  const client = await serverApi();
  const { data, response } = await client.GET("/api/v1/auth/me");
  if (response.status === 401) return null;
  if (!response.ok || !data) throw new Error(`Session check failed (${response.status})`);
  return data;
}

export type PlanCatalogue = components["schemas"]["CatalogueOut"];

/**
 * The public plan catalogue for the marketing site (no cookies, cached for 5 minutes).
 * Returns null when the API can't be reached, so the pricing page can say so instead of failing.
 */
export async function getPlanCatalogue(): Promise<PlanCatalogue | null> {
  try {
    const res = await fetch(`${backend}/api/v1/plans`, { next: { revalidate: 300 } });
    return res.ok ? ((await res.json()) as PlanCatalogue) : null;
  } catch {
    return null;
  }
}

/**
 * Title and link preview for a studio's public page (gallery, guest page, studio page, document):
 * the studio's name, never ours, so shared links look like the studio's own. Falls back quietly.
 */
export async function studioPageMetadata(
  path: string,
  pick: (data: Record<string, unknown>) => { title?: string; studio?: string },
  fallback: string,
): Promise<{ title: { absolute: string }; robots: { index: false }; openGraph?: Record<string, string> }> {
  try {
    const res = await fetch(`${backend}${path}`, { next: { revalidate: 60 } });
    if (res.ok) {
      const { title, studio } = pick((await res.json()) as Record<string, unknown>);
      const name = [title, studio].filter(Boolean).join(" · ") || fallback;
      return {
        title: { absolute: name },
        robots: { index: false },
        openGraph: { title: name, siteName: studio ?? name, type: "website" },
      };
    }
  } catch {
    // The API being away mustn't break the page; it only loses its nicer title.
  }
  return { title: { absolute: fallback }, robots: { index: false } };
}
