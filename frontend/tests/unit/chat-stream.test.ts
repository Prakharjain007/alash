import { expect, it } from "vitest";

import { readChatStream } from "@/features/assistant/chat-stream";
import { ApiError } from "@/lib/api/errors";

function body(...chunks: string[]) {
  const encoder = new TextEncoder();
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
}

it("passes each piece on and returns the final reply, across split chunks", async () => {
  const pieces: string[] = [];
  const reply = await readChatStream(
    body(
      'event: delta\ndata: {"text":"Two "}\n\nevent: delta\nda',
      'ta: {"text":"tasks \\u2014 ₹5,000"}\r\n\r\n',
      ": keep-alive\n\n",
      'event: done\ndata: {"answer":"Two tasks — ₹5,000","links":[]}\n\n',
    ),
    (text) => pieces.push(text),
  );
  expect(pieces).toEqual(["Two ", "tasks — ₹5,000"]);
  expect(reply).toEqual({ answer: "Two tasks — ₹5,000", links: [] });
});

it("turns an error event into an ApiError with its status and code", async () => {
  const failure = readChatStream(
    body('event: error\ndata: {"status":503,"code":"assistant_unavailable","message":"Try again."}\n\n'),
    () => {},
  );
  await expect(failure).rejects.toMatchObject({ status: 503, code: "assistant_unavailable" });
  await expect(failure).rejects.toBeInstanceOf(ApiError);
});

it("treats a stream that ends without a reply as cut off", async () => {
  await expect(
    readChatStream(body('event: delta\ndata: {"text":"Half"}\n\n'), () => {}),
  ).rejects.toMatchObject({
    status: 0,
    code: "network_error",
  });
});
