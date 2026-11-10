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
