import type { components } from "./schema";

export type ErrorBody = components["schemas"]["ErrorResponse"];
export type Clash = components["schemas"]["Clash"];

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details?: unknown,
    readonly requestId?: string | null,
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** Field-level messages from a 422, keyed by field path (e.g. "functions.0.event_date"). */
  fieldErrors(): Record<string, string> {
    if (this.code !== "validation_error" || !Array.isArray(this.details)) return {};
    const out: Record<string, string> = {};
    for (const item of this.details as { field?: string; message?: string }[]) {
      if (item.field && item.message) out[item.field] = item.message.replace(/^Value error, /, "");
    }
    return out;
  }

  clashes(): Clash[] {
    if (this.code !== "booking_clash") return [];
    return ((this.details as { clashes?: Clash[] } | undefined)?.clashes ?? []) as Clash[];
  }
}

type FetchResult<T> = { data?: T; error?: unknown; response: Response };

/** Unwraps an openapi-fetch call: returns data or throws a typed ApiError. */
export async function call<T>(request: Promise<FetchResult<T>>): Promise<T> {
  let result: FetchResult<T>;
  try {
    result = await request;
  } catch {
    throw new ApiError(0, "network_error", "Can't reach the server. Check your connection and try again.");
  }
  if (!result.response.ok) {
    const body = (result.error as ErrorBody | undefined)?.error;
    throw new ApiError(
      result.response.status,
      body?.code ?? "http_error",
      body?.message ?? "Something went wrong. Please try again.",
      body?.details,
      body?.request_id,
    );
  }
  return result.data as T;
}
