import { describe, expect, it, vi } from "vitest";

import { UploadHttpError, withRetry } from "@/features/media/retry";
import { UploadManager, type Resume, type Ticket, type UploadDeps } from "@/features/media/uploads/manager";
import { MemoryPersistence, type SavedUpload } from "@/features/media/uploads/persist";
import { withoutSource } from "@/features/media/uploads/sources";
import { ApiError } from "@/lib/api/errors";

const PART = 4;
const OWNER = "user-1:studio-1";
const photo = (name: string, size = 14, lastModified = 1_700_000_000_000) =>
  new File([new Uint8Array(size).fill(7)], name, { type: "image/jpeg", lastModified });

/** A fake API + storage: tracks which parts it holds, like R2's ListParts. */
function fakeServer() {
  const uploads = new Map<string, { count: number; parts: Set<number>; completed: boolean }>();
  let next = 0;
  const urls = (photoId: string, numbers: number[]) =>
    numbers.map((n) => ({ part_number: n, url: `put:${photoId}:${n}` }));
  const calls = { tickets: 0, puts: [] as string[], completes: 0, resumes: 0, aborts: [] as string[] };
  const deps = {
    async ticket(_folder: string, file: { size: number }): Promise<Ticket> {
      calls.tickets++;
      const id = `p${++next}`;
      const count = Math.ceil(file.size / PART);
      uploads.set(id, { count, parts: new Set(), completed: false });
      return {
        photo_id: id,
        upload_token: `t-${id}`,
        part_size: PART,
        part_count: count,
        parts: urls(
          id,
          [...Array(count).keys()].map((i) => i + 1),
        ),
      };
    },
    async resume(photoId: string): Promise<Resume> {
      calls.resumes++;
      const u = uploads.get(photoId)!;
      const done = [...u.parts].sort();
      const missing = [...Array(u.count).keys()].map((i) => i + 1).filter((n) => !u.parts.has(n));
      return {
        completed: u.completed,
        part_size: PART,
        part_count: u.count,
        done_parts: done,
        parts: urls(photoId, missing),
      };
    },
    async complete(photoId: string) {
      calls.completes++;
      const u = uploads.get(photoId)!;
      if (u.parts.size !== u.count) throw new ApiError(422, "upload_incomplete", "missing parts");
      u.completed = true;
    },
    async abort(photoId: string) {
      calls.aborts.push(photoId);
      uploads.delete(photoId);
    },
    async putPart(url: string, body: Blob, onProgress: (n: number) => void) {
      const [, id, n] = url.split(":");
      calls.puts.push(`${id}:${n}`);
      onProgress(body.size);
      uploads.get(id)!.parts.add(Number(n));
    },
    probe: async () => true,
  };
  return { uploads, calls, deps };
}

function manager(
  deps: Partial<UploadDeps> & Omit<UploadDeps, "persistence" | "retry">,
  persistence = new MemoryPersistence(),
) {
  return {
    persistence,
    uploads: new UploadManager({
      persistence,
      retry: { baseMs: 1, sleep: async () => undefined },
      probeEveryMs: 5,
      ...deps,
    }),
  };
}

async function until(check: () => boolean, ms = 2000) {
  const end = Date.now() + ms;
  while (!check()) {
    if (Date.now() > end) throw new Error("timed out");
    await new Promise((r) => setTimeout(r, 5));
  }
}

describe("upload queue", () => {
  it("uploads every part, then completes once", async () => {
    const server = fakeServer();
    const { uploads } = manager(server.deps);
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("A.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect([...server.calls.puts].sort()).toEqual(["p1:1", "p1:2", "p1:3", "p1:4"]);
    expect(server.calls.completes).toBe(1);
  });

  it("after a reload, resumes from the last finished part, never from the start", async () => {
    const server = fakeServer();
    const persistence = new MemoryPersistence();
    const file = photo("B.jpg", 14);
    // the page closed after parts 1 and 2 reached storage
    const ticket = await server.deps.ticket("folder-1", file);
    server.uploads.get(ticket.photo_id)!.parts = new Set([1, 2]);
    const saved: SavedUpload = {
      id: "u1",
      owner: OWNER,
      folderId: "folder-1",
      orderId: "order-1",
      name: file.name,
      size: file.size,
      lastModified: file.lastModified,
      type: file.type,
      photoId: ticket.photo_id,
      token: ticket.upload_token,
      partSize: PART,
      partCount: 4,
      doneParts: [1, 2],
      finished: false,
      source: null,
      updatedAt: Date.now(),
    };
    await persistence.put(saved);

    const { uploads } = manager(server.deps, persistence);
    await uploads.start(OWNER);
    expect(uploads.getSnapshot()).toMatchObject([{ state: "needs_file", loaded: 8 }]);
    expect(uploads.supply(withoutSource([photo("other.jpg"), file]))).toBe(1); // matched by fingerprint
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect(server.calls.puts).toEqual(expect.arrayContaining(["p1:3", "p1:4"]));
    expect(server.calls.puts).toHaveLength(2); // parts 1 and 2 were never sent again
    expect(server.calls.tickets).toBe(1); // the same upload, not a new one
    expect((await persistence.all(OWNER))[0].finished).toBe(true);
  });

  it("skips files already uploaded to the folder when they're picked again", async () => {
    const server = fakeServer();
    const { uploads } = manager(server.deps);
    await uploads.start(OWNER);
    const file = photo("C.jpg");
    uploads.add("folder-1", "order-1", withoutSource([file]));
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    const again = uploads.add("folder-1", "order-1", withoutSource([photo("C.jpg"), photo("D.jpg")]));
    expect(again).toEqual({ queued: 1, alreadyDone: 1 });
    await until(() => uploads.getSnapshot().every((u) => u.state === "done"));
    expect(server.calls.tickets).toBe(2);
  });

  it("waits out a lost connection without using up retries", async () => {
    const server = fakeServer();
    let online = false;
    let drops = 0;
    const { uploads } = manager({
      ...server.deps,
      probe: async () => online,
      async putPart(url, body, onProgress) {
        if (!online) {
          drops++;
          throw new UploadHttpError(0);
        }
        return server.deps.putPart(url, body, onProgress);
      },
    });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("E.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "offline");
    expect(uploads.isOnline).toBe(false);
    online = true; // the probe sees the network back and the queue carries on
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect(drops).toBeGreaterThan(0);
    expect(server.calls.completes).toBe(1);
  });

  it("refreshes signed URLs that expired during a long pause", async () => {
    const server = fakeServer();
    const expired = new Set<string>();
    const { uploads } = manager({
      ...server.deps,
      async putPart(url, body, onProgress) {
        if (url.endsWith(":3") && !expired.has(url)) {
          expired.add(url);
          throw new UploadHttpError(403);
        }
        return server.deps.putPart(url, body, onProgress);
      },
    });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("F.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect(server.calls.resumes).toBeGreaterThan(0);
  });

  it("discard forgets waiting uploads and aborts them on the server", async () => {
    const server = fakeServer();
    const persistence = new MemoryPersistence();
    const ticket = await server.deps.ticket("folder-1", { size: 14 });
    await persistence.put({
      id: "u2",
      owner: OWNER,
      folderId: "folder-1",
      orderId: "order-1",
      name: "G.jpg",
      size: 14,
      lastModified: 1,
      type: "image/jpeg",
      photoId: ticket.photo_id,
      token: ticket.upload_token,
      doneParts: [1],
      finished: false,
      source: null,
      updatedAt: Date.now(),
    });
    const { uploads } = manager(server.deps, persistence);
    await uploads.start(OWNER);
    await uploads.forgetWaiting();
    expect(uploads.getSnapshot()).toEqual([]);
    expect(await persistence.all(OWNER)).toEqual([]);
    expect(server.calls.aborts).toEqual([ticket.photo_id]);
  });

  it("never shows one account's unfinished uploads to another", async () => {
    const persistence = new MemoryPersistence();
    await persistence.put({
      id: "u3",
      owner: "someone-else:studio-9",
      folderId: "f",
      orderId: "o",
      name: "H.jpg",
      size: 1,
      lastModified: 1,
      type: "image/jpeg",
      doneParts: [],
      finished: false,
      source: null,
      updatedAt: Date.now(),
    });
    const { uploads } = manager(fakeServer().deps, persistence);
    await uploads.start(OWNER);
    expect(uploads.getSnapshot()).toEqual([]);
  });
});

describe("retries while offline", () => {
  it("doesn't count failures that happened while the network was down", async () => {
    let calls = 0;
    const fn = vi.fn(async () => {
      calls++;
      if (calls < 5) throw new UploadHttpError(0);
      return "ok";
    });
    const waits = vi.fn(async () => calls < 4); // the first three failures were offline
    await expect(
      withRetry(fn, { attempts: 2, sleep: async () => undefined, waitForNetwork: waits }),
    ).resolves.toBe("ok");
    expect(fn).toHaveBeenCalledTimes(5);
  });
});
