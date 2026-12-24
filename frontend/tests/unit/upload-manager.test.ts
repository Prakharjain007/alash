import { describe, expect, it, vi } from "vitest";

import { UploadHttpError, withRetry } from "@/features/media/retry";
import { DriveHttpError, type DriveReply } from "@/features/media/uploads/drive-upload";
import { Md5 } from "@/features/media/uploads/md5";
import {
  ALREADY_THERE,
  UploadManager,
  type Completion,
  type RestartReason,
  type Ticket,
  type UploadDeps,
} from "@/features/media/uploads/manager";
import { MemoryPersistence, type SavedUpload } from "@/features/media/uploads/persist";
import { withoutSource } from "@/features/media/uploads/sources";
import { ApiError } from "@/lib/api/errors";

const CHUNK = 4;
const OWNER = "user-1:studio-1";
const photo = (name: string, size = 14, lastModified = 1_700_000_000_000) =>
  new File([new Uint8Array(size).fill(7)], name, { type: "image/jpeg", lastModified });

/**
 * A fake API + Google Drive: each upload has a session that keeps the bytes it was sent and
 * answers like Google (Range of what it has, the file id when the last byte arrives).
 */
function fakeServer() {
  type Session = { photoId: string; drive: string; size: number; received: number; fileId?: string };
  const sessions = new Map<string, Session>();
  const photos = new Map<string, { name: string; size: number; completed?: Completion; session: string }>();
  let next = 0;
  let drives = ["d1", "d2"];
  const calls = {
    tickets: 0,
    chunks: [] as string[], // "session:start"
    asks: 0,
    completes: [] as Completion[],
    restarts: [] as RestartReason[],
    aborts: [] as string[],
    copies: 0,
  };
  const open = (photoId: string, size: number): Ticket => {
    const url = `s${++next}`;
    sessions.set(url, { photoId, drive: drives[0]!, size, received: 0 });
    photos.get(photoId)!.session = url;
    return {
      photo_id: photoId,
      drive_upload_url: url,
      chunk_size: CHUNK,
      thumb: { url: `thumb:${photoId}` },
      display: { url: `display:${photoId}` },
    };
  };
  const deps: Omit<UploadDeps, "persistence" | "retry"> = {
    async tickets(_folder, files) {
      calls.tickets++;
      return files.map((file) => {
        for (const p of photos.values())
          if (p.completed && p.name === file.name && p.size === file.size) return ALREADY_THERE;
        const id = `p${photos.size + 1}`;
        photos.set(id, { name: file.name, size: file.size, session: "" });
        return open(id, file.size);
      });
    },
    async restart(photoId, reason) {
      calls.restarts.push(reason);
      if (reason === "full") drives = drives.slice(1);
      return open(photoId, photos.get(photoId)!.size);
    },
    async complete(photoId, done) {
      const p = photos.get(photoId)!;
      const session = sessions.get(p.session)!;
      if (done.drive_file_id !== session.fileId)
        throw new ApiError(422, "upload_incomplete", "not this file");
      calls.completes.push(done);
      p.completed = done;
    },
    async abort(photoId) {
      calls.aborts.push(photoId);
      photos.delete(photoId);
    },
    async sendChunk(url, file, start, chunk, onProgress): Promise<DriveReply> {
      const s = sessions.get(url);
      if (!s) throw new DriveHttpError(404, "notFound");
      calls.chunks.push(`${url}:${start}`);
      if (start !== s.received) throw new DriveHttpError(400, "badRange");
      const end = Math.min(file.size, start + chunk);
      onProgress(end - start);
      s.received = end;
      if (end < s.size) return { done: false, received: end };
      s.fileId = `file-${url}`;
      return { done: true, fileId: s.fileId };
    },
    async askDrive(url) {
      calls.asks++;
      const s = sessions.get(url);
      if (!s) throw new DriveHttpError(404, "notFound");
      return s.fileId ? { done: true, fileId: s.fileId } : { done: false, received: s.received };
    },
    makeCopies: async () => ({ thumb: new Blob(["t"]), display: new Blob(["d"]), width: 3000, height: 2000 }),
    async putCopy() {
      calls.copies++;
    },
    md5: async () => "0".repeat(32),
    probe: async () => true,
  };
  return { sessions, photos, calls, deps, drive: () => drives[0] };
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

const saved = (over: Partial<SavedUpload>): SavedUpload => ({
  id: "u1",
  owner: OWNER,
  folderId: "folder-1",
  orderId: "order-1",
  name: "X.jpg",
  size: 14,
  lastModified: 1_700_000_000_000,
  type: "image/jpeg",
  finished: false,
  source: null,
  updatedAt: Date.now(),
  ...over,
});

describe("upload queue (straight to Drive)", () => {
  it("sends the file in chunks, makes the web copies and completes once", async () => {
    const server = fakeServer();
    const { uploads } = manager(server.deps);
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("A.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect(server.calls.chunks).toEqual(["s1:0", "s1:4", "s1:8", "s1:12"]);
    expect(server.calls.copies).toBe(2);
    expect(server.calls.completes).toEqual([
      { drive_file_id: "file-s1", md5: "0".repeat(32), width: 3000, height: 2000, has_copies: true },
    ]);
  });

  it("sends the original while the copies and the MD5 are still being made, then waits for both", async () => {
    const server = fakeServer();
    const finish: (() => void)[] = [];
    const later = <T>(value: T) => new Promise<T>((go) => finish.push(() => go(value)));
    const { uploads } = manager({
      ...server.deps,
      makeCopies: () => later({ thumb: new Blob(["t"]), display: new Blob(["d"]), width: 30, height: 20 }),
      md5: () => later("1".repeat(32)),
    });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("A.jpg")]));
    await until(() => server.calls.chunks.length === 4); // every byte is with Google already
    await new Promise((r) => setTimeout(r, 20));
    expect(server.calls.completes).toEqual([]);
    finish.forEach((go) => go());
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect(server.calls.completes).toMatchObject([{ md5: "1".repeat(32), width: 30, has_copies: true }]);
  });

  it("asks for several files' tickets at once, and a reload carries on with those same uploads", async () => {
    const server = fakeServer();
    const persistence = new MemoryPersistence();
    const files = ["a", "b", "c", "d", "e", "f"].map((n) => photo(`${n}.jpg`));
    let open = true;
    const first = manager(
      {
        ...server.deps,
        async sendChunk(url, file, start, chunk, onProgress) {
          if (!open || start >= 8) return new Promise<DriveReply>(() => undefined); // the page is closed here
          return server.deps.sendChunk(url, file, start, chunk, onProgress);
        },
      },
      persistence,
    ).uploads;
    await first.start(OWNER);
    first.add("folder-1", "order-1", withoutSource(files));
    await until(() => [...server.sessions.values()].filter((s) => s.received === 8).length === 3);
    open = false;
    expect(server.calls.tickets).toBe(1);
    expect(server.photos.size).toBe(6);

    const sentBefore = server.calls.chunks.length;
    const second = manager(server.deps, persistence).uploads;
    await second.start(OWNER);
    expect(second.supply(withoutSource(files))).toBe(6);
    await until(() => second.getSnapshot().every((u) => u.state === "done"));
    expect(server.calls.tickets).toBe(1); // no new uploads: the saved ones, waiting files included
    expect(server.photos.size).toBe(6);
    expect(server.calls.chunks.length - sentBefore).toBe(3 * 2 + 3 * 4); // only what was missing
    expect(server.calls.completes).toHaveLength(6);
    expect(server.calls.completes.every((c) => c.has_copies)).toBe(true);
  });

  it("a file refused in a batch asks again alone, and the others carry on", async () => {
    const server = fakeServer();
    const asked: number[] = [];
    const { uploads } = manager({
      ...server.deps,
      async tickets(folder, files) {
        asked.push(files.length);
        const answers = await server.deps.tickets(
          folder,
          files.filter((f) => f.name !== "bad.jpg"),
        );
        return files.map((f) =>
          f.name === "bad.jpg" ? { refused: "bad.jpg: too large" } : answers.shift()!,
        );
      },
    });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("a.jpg"), photo("bad.jpg"), photo("c.jpg")]));
    await until(() => uploads.getSnapshot().every((u) => u.state === "done" || u.state === "failed"));
    expect(uploads.getSnapshot().map((u) => u.state)).toEqual(["done", "failed", "done"]);
    expect(uploads.getSnapshot()[1]?.error).toBe("bad.jpg: too large");
    expect(asked[0]).toBe(3);
  });

  it("without web copies, the server is told to make them", async () => {
    const server = fakeServer();
    const { uploads } = manager({ ...server.deps, makeCopies: async () => null });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("A2.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect(server.calls.completes[0]).toMatchObject({ has_copies: false, width: null });
  });

  it("after a reload, asks Google where it stopped and sends only the rest", async () => {
    const server = fakeServer();
    const persistence = new MemoryPersistence();
    const file = photo("B.jpg", 14);
    // the page closed after 8 bytes reached Google (the saved count lags behind at 4)
    const ticket = (await server.deps.tickets("folder-1", [file]))[0] as Ticket;
    server.sessions.get(ticket.drive_upload_url)!.received = 8;
    await persistence.put(
      saved({
        name: file.name,
        photoId: ticket.photo_id,
        sessionUrl: ticket.drive_upload_url,
        chunkSize: CHUNK,
        sent: 4,
        md5: "",
        copiesDone: true,
        width: 10,
        height: 20,
      }),
    );

    const { uploads } = manager(server.deps, persistence);
    await uploads.start(OWNER);
    expect(uploads.getSnapshot()).toMatchObject([{ state: "needs_file", loaded: 4 }]);
    expect(uploads.supply(withoutSource([photo("other.jpg"), file]))).toBe(1); // matched by fingerprint
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect(server.calls.asks).toBe(2); // on return (is it whole already?) and just before sending
    expect(server.calls.chunks).toEqual(["s1:8", "s1:12"]); // the first 8 bytes never went again
    expect(server.calls.tickets).toBe(1); // the same upload, not a new one
    expect(server.calls.completes[0]).toMatchObject({ md5: null, width: 10, has_copies: true });
    expect((await persistence.all(OWNER))[0].finished).toBe(true);
  });

  it("a dropped chunk is picked up from what Google actually has", async () => {
    const server = fakeServer();
    let broken = false;
    const { uploads } = manager({
      ...server.deps,
      async sendChunk(url, file, start, chunk, onProgress) {
        if (start === 4 && !broken) {
          broken = true;
          server.sessions.get(url)!.received = 6; // half the chunk arrived before the line dropped
          throw new DriveHttpError(0, "");
        }
        return server.deps.sendChunk(url, file, start, chunk, onProgress);
      },
    });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("C.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect(server.calls.chunks).toEqual(["s1:0", "s1:6", "s1:10"]);
  });

  it("a Drive that fills up mid-file moves the file to the next Drive", async () => {
    const server = fakeServer();
    let full = true;
    const { uploads } = manager({
      ...server.deps,
      async sendChunk(url, file, start, chunk, onProgress) {
        if (start === 8 && full) {
          full = false;
          throw new DriveHttpError(403, "storageQuotaExceeded");
        }
        return server.deps.sendChunk(url, file, start, chunk, onProgress);
      },
    });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("D.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect(server.calls.restarts).toEqual(["full"]);
    expect(server.drive()).toBe("d2");
    expect(server.calls.completes[0]?.drive_file_id).toBe("file-s2");
  });

  it("an expired session or a damaged file is sent again from the start", async () => {
    const server = fakeServer();
    let damaged = true;
    const { uploads } = manager({
      ...server.deps,
      async complete(photoId, done, upload) {
        if (damaged) {
          damaged = false;
          throw new ApiError(422, "upload_corrupt", "checksum");
        }
        return server.deps.complete(photoId, done, upload);
      },
    });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("E.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect(server.calls.restarts).toEqual(["corrupt"]);
    expect(server.calls.chunks.filter((c) => c.startsWith("s2:"))).toHaveLength(4);
  });

  it("skips files already in the folder", async () => {
    const server = fakeServer();
    const { uploads } = manager(server.deps);
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("F.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    const again = uploads.add("folder-1", "order-1", withoutSource([photo("F.jpg"), photo("G.jpg")]));
    expect(again).toEqual({ queued: 1, alreadyDone: 1 });
    await until(() => uploads.getSnapshot().every((u) => u.state === "done"));
    expect(server.calls.chunks.filter((c) => c.startsWith("s1:"))).toHaveLength(4); // F went once

    // another browser (no local history): the server says it's already there, nothing is sent
    const other = manager(server.deps).uploads;
    await other.start(OWNER);
    const before = server.calls.chunks.length;
    other.add("folder-1", "order-1", withoutSource([photo("F.jpg")]));
    await until(() => other.getSnapshot()[0]?.state === "done");
    expect(server.calls.chunks.length).toBe(before);
  });

  it("waits out a lost connection without using up retries", async () => {
    const server = fakeServer();
    let online = false;
    let drops = 0;
    const { uploads } = manager({
      ...server.deps,
      probe: async () => online,
      async sendChunk(url, file, start, chunk, onProgress) {
        if (!online) {
          drops++;
          throw new DriveHttpError(0, "");
        }
        return server.deps.sendChunk(url, file, start, chunk, onProgress);
      },
    });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("H.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "offline");
    expect(uploads.isOnline).toBe(false);
    online = true; // the probe sees the network back and the queue carries on
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    expect(drops).toBeGreaterThan(0);
    expect(server.calls.completes).toHaveLength(1);
  });

  it("tries that keep failing step aside and come back by themselves, while others carry on", async () => {
    const server = fakeServer();
    let down = true;
    let rounds = 0;
    const { uploads } = manager({
      ...server.deps,
      comeBackMs: (round) => {
        rounds = round;
        if (round === 3) down = false;
        return 5;
      },
      async complete(photoId, done, upload) {
        if (down && photoId === "p1") throw new ApiError(503, "drive_unavailable", "Google is busy");
        return server.deps.complete(photoId, done, upload);
      },
    });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("R1.jpg"), photo("R2.jpg")]));
    await until(() => uploads.getSnapshot().every((u) => u.state === "done"));
    expect(rounds).toBe(3);
    expect(server.calls.chunks.filter((c) => c.startsWith("s1:"))).toHaveLength(4); // nothing sent twice
  });

  it("gives up only when it's told to, and says why", async () => {
    const server = fakeServer();
    const { uploads } = manager({
      ...server.deps,
      comeBackMs: (round) => (round > 2 ? null : 1),
      async complete() {
        throw new ApiError(503, "drive_unavailable", "Google is busy");
      },
    });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("S.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "failed");
    expect(uploads.getSnapshot()[0]?.error).toBe("Google is busy");
  });

  it("a line that cuts out every few bytes still gets the photo through", async () => {
    const server = fakeServer();
    let cuts = 0;
    const { uploads } = manager({
      ...server.deps,
      comeBackMs: () => null, // must not need it
      async sendChunk(url, file, start, _chunk, onProgress) {
        const s = server.sessions.get(url)!;
        if (start + 1 < s.size) {
          s.received = start + 1; // one more byte each time, then the line drops
          cuts++;
          throw new DriveHttpError(0, "");
        }
        return server.deps.sendChunk(url, file, start, 64, onProgress);
      },
    });
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("T.jpg", 40)]));
    await until(() => ["done", "failed"].includes(uploads.getSnapshot()[0]?.state ?? ""));
    expect(uploads.getSnapshot()[0]?.state).toBe("done");
    expect(cuts).toBe(39);
  });

  it("a photo deleted since its upload is sent again when it's picked again", async () => {
    const server = fakeServer();
    const { uploads } = manager(server.deps);
    await uploads.start(OWNER);
    uploads.add("folder-1", "order-1", withoutSource([photo("U.jpg")]));
    await until(() => uploads.getSnapshot()[0]?.state === "done");
    server.photos.clear(); // the studio deleted it
    uploads.add("folder-1", "order-1", withoutSource([photo("U.jpg")]));
    await until(() => server.calls.completes.length === 2);
    await until(() => uploads.getSnapshot()[0]?.state === "done");
  });

  it("two tabs never send the same photo", async () => {
    const server = fakeServer();
    const persistence = new MemoryPersistence();
    const held = new Set<string>();
    const lock = async (id: string) => {
      if (held.has(id)) return null;
      held.add(id);
      return () => void held.delete(id);
    };
    const file = photo("V.jpg");
    const [t] = (await server.deps.tickets("folder-1", [file])) as Ticket[];
    await persistence.put(
      saved({ id: "u9", name: "V.jpg", photoId: t!.photo_id, sessionUrl: "s1", chunkSize: 4, sent: 0 }),
    );
    const one = manager({ ...server.deps, lock }, persistence).uploads;
    const two = manager({ ...server.deps, lock }, persistence).uploads;
    await one.start(OWNER);
    await two.start(OWNER);
    one.supply(withoutSource([file]));
    two.supply(withoutSource([file]));
    await until(() => one.getSnapshot()[0]?.state === "done");
    expect(two.getSnapshot()[0]?.comingBack).toBe(true);
    expect(server.calls.chunks).toHaveLength(4);
    two.setOnline(false);
    two.setOnline(true); // comes back at once instead of in 15 seconds, and finds it finished
    await until(() => two.getSnapshot()[0]?.state === "done");
    expect(server.calls.chunks).toHaveLength(4);
    expect(server.calls.completes).toHaveLength(1);
  });

  it("a photo Google already has whole is finished after a reload without its file", async () => {
    const server = fakeServer();
    const persistence = new MemoryPersistence();
    const [t] = (await server.deps.tickets("folder-1", [photo("W.jpg")])) as Ticket[];
    Object.assign(server.sessions.get("s1")!, { received: 14, fileId: "file-s1" });
    await persistence.put(
      saved({
        id: "u8",
        name: "W.jpg",
        photoId: t!.photo_id,
        sessionUrl: "s1",
        sent: 8,
        md5: "0".repeat(32),
      }),
    );
    const { uploads } = manager(server.deps, persistence);
    await uploads.start(OWNER);
    expect(server.calls.completes).toHaveLength(1);
    expect(server.calls.chunks).toHaveLength(0);
    expect((await persistence.all(OWNER))[0]?.finished).toBe(true);
  });

  it("discard forgets waiting uploads and aborts them on the server", async () => {
    const server = fakeServer();
    const persistence = new MemoryPersistence();
    const ticket = (
      await server.deps.tickets("folder-1", [{ name: "I.jpg", size: 14, type: "image/jpeg" }])
    )[0] as Ticket;
    await persistence.put(
      saved({ id: "u2", name: "I.jpg", photoId: ticket.photo_id, sessionUrl: "s1", sent: 4 }),
    );
    const { uploads } = manager(server.deps, persistence);
    await uploads.start(OWNER);
    await uploads.forgetWaiting();
    expect(uploads.getSnapshot()).toEqual([]);
    expect(await persistence.all(OWNER)).toEqual([]);
    expect(server.calls.aborts).toEqual([ticket.photo_id]);
  });

  it("never shows one account's unfinished uploads to another", async () => {
    const persistence = new MemoryPersistence();
    await persistence.put(saved({ id: "u3", owner: "someone-else:studio-9" }));
    const { uploads } = manager(fakeServer().deps, persistence);
    await uploads.start(OWNER);
    expect(uploads.getSnapshot()).toEqual([]);
  });
});

describe("md5", () => {
  const hex = (text: string, step = 1000) => {
    const bytes = new TextEncoder().encode(text);
    const h = new Md5();
    for (let i = 0; i < bytes.length; i += step) h.update(bytes.subarray(i, i + step));
    return h.hex();
  };
  it("matches the RFC 1321 vectors, however the input is sliced", () => {
    expect(hex("")).toBe("d41d8cd98f00b204e9800998ecf8427e");
    expect(hex("abc")).toBe("900150983cd24fb0d6963f7d28e17f72");
    expect(hex("message digest", 3)).toBe("f96b697d7cb7938d525a2f31aaf161d0");
    const long = "1234567890".repeat(8);
    expect(hex(long)).toBe("57edf4a22be3c955ac49da2e2107b67a");
    expect(hex(long, 7)).toBe("57edf4a22be3c955ac49da2e2107b67a");
    expect(hex("a".repeat(1_000_000), 65_537)).toBe("7707d6ae4e027c70eea2a935c2296f21");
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
