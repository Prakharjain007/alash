import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

type ChatInput = components["schemas"]["ChatInput"];
export type ChatResponse = components["schemas"]["ChatResponse"];

const CUT_OFF = "The answer was cut off. Check your connection and try again.";

/**
 * Reads the assistant's server-sent events: `delta` pieces of the answer as it is written, then one
 * `done` (the full reply) or one `error`. Pieces go to `onDelta`; the full reply is returned.
 */
export async function readChatStream(
  body: ReadableStream<Uint8Array>,
  onDelta: (text: string) => void,
): Promise<ChatResponse> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      buffer = buffer.replace(/\r\n/g, "\n");
      let end: number;
      while ((end = buffer.indexOf("\n\n")) !== -1) {
        const block = buffer.slice(0, end);
        buffer = buffer.slice(end + 2);
        let name = "message";
        const data: string[] = [];
        for (const line of block.split("\n")) {
          if (line.startsWith("event:")) name = line.slice(6).trim();
          else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
        }
        if (!data.length) continue;
        const payload: unknown = JSON.parse(data.join("\n"));
        if (name === "delta") onDelta((payload as { text: string }).text);
        else if (name === "done") return payload as ChatResponse;
        else if (name === "error") {
          const failure = payload as { status: number; code: string; message: string };
          throw new ApiError(failure.status, failure.code, failure.message);
        }
      }
      if (done) break;
    }
  } finally {
    reader.releaseLock();
  }
  throw new ApiError(0, "network_error", CUT_OFF);
}

/** Asks the studio assistant and streams the answer. Errors before the first words throw as usual. */
export async function streamChat(
  input: ChatInput,
  signal: AbortSignal,
  onDelta: (text: string) => void,
): Promise<ChatResponse> {
  const started = performance.now();
  const requestId = input.request_id ?? globalThis.crypto?.randomUUID?.();
  let firstTokenMs: number | undefined;
  let reply: ChatResponse;
  try {
    const body = await call(
      api.POST("/api/v1/assistant/chat/stream", {
        body: { ...input, request_id: requestId },
        signal,
        parseAs: "stream",
      }),
    );
    if (!body) throw new ApiError(0, "network_error", CUT_OFF);
    reply = await readChatStream(body, (delta) => {
      if (delta && firstTokenMs === undefined) firstTokenMs = performance.now() - started;
      onDelta(delta);
    });
  } catch (failure) {
    const networkFailure =
      !(failure instanceof ApiError) || failure.status === 0 || failure.code === "assistant_reply_saved";
    if (signal.aborted || !requestId || !networkFailure) throw failure;
    // Recover the completed answer and any still-pending approval from Postgres.
    // A reconnect does not submit the question or run a tool a second time.
    try {
      reply = await call(
        api.GET("/api/v1/assistant/replies/{request_id}", {
          params: { path: { request_id: requestId } },
          signal,
        }),
      );
    } catch {
      throw failure;
    }
  }
  if (reply.route && !signal.aborted) {
    void api
      .POST("/api/v1/assistant/timing", {
        body: { route: reply.route, duration_ms: performance.now() - started, first_token_ms: firstTokenMs },
      })
      .catch(() => undefined);
  }
  return reply;
}
