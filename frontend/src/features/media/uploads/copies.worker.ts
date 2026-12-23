/**
 * Decoding photos for their web copies and hashing originals, off the page's thread: the app stays
 * smooth while uploading, and a hidden or minimised tab keeps its speed.
 */

import { makeWebCopies, WebCopyError } from "@/features/shares/web-copies";

import { md5OfBlob } from "./md5";

export type Job = { id: number; kind: "copies" | "md5"; file: Blob };
export type JobDone = { id: number; value?: unknown; error?: string; forStudio?: boolean };

const scope = self as unknown as {
  onmessage: ((e: MessageEvent<Job>) => void) | null;
  postMessage(message: JobDone): void;
};

scope.onmessage = async ({ data: { id, kind, file } }) => {
  try {
    scope.postMessage({ id, value: kind === "md5" ? await md5OfBlob(file) : await makeWebCopies(file) });
  } catch (e) {
    const error = e instanceof Error ? e.message : "This photo couldn't be read here.";
    scope.postMessage({ id, error, forStudio: e instanceof WebCopyError });
  }
};
