"use client";

import createClient, { type Middleware } from "openapi-fetch";

import type { paths } from "./schema";

function readCookie(name: string): string | undefined {
  return document.cookie
    .split("; ")
    .find((part) => part.startsWith(`${name}=`))
    ?.slice(name.length + 1);
}

// Echo the CSRF cookie on every state-changing request (ADR 0004).
const csrf: Middleware = {
  onRequest({ request }) {
    if (!["GET", "HEAD", "OPTIONS"].includes(request.method)) {
      const token = readCookie("csrf_token");
      if (token) request.headers.set("X-CSRF-Token", decodeURIComponent(token));
    }
    return request;
  },
};

/** Typed client generated from backend/openapi.json. Same-origin, cookies included. */
export const api = createClient<paths>({ baseUrl: "", credentials: "same-origin" });
api.use(csrf);
