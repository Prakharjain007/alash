import { describe, expect, it } from "vitest";

import { DriveHttpError, type DriveReply } from "@/features/media/uploads/drive-upload";
import { UploadManager, type Ticket, type UploadDeps } from "@/features/media/uploads/manager";
import { Pace } from "@/features/media/uploads/pace";
import { MemoryPersistence } from "@/features/media/uploads/persist";
import { withoutSource } from "@/features/media/uploads/sources";
import { ApiError } from "@/lib/api/errors";

/** Repeatable "random" numbers, so a failing run can be run again. */
function dice(seed: number) {
  return () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 2 ** 32;
  };
}

const SIZE = 200;
const contents = (n: number) => Uint8Array.from({ length: SIZE }, (_, i) => (n * 31 + i * 7) % 256);
const pause = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

/** Google and our API behind a bad line. Each file's bytes are kept, to compare at the end. */
function badLine(seed: number) {
  const roll = dice(seed);
  type Session = { photo: string; bytes: number[]; fileId?: string; spoiled: boolean };
  const sessions = new Map<string, Session>();
  const photos = new Map<string, { name: string; whole?: number[]; completions: number }>();
  const state = { online: true, dead: false, faults: 0 };
  let next = 0;
  const fault = (chance: number, error: () => Error) => {
    if (state.dead) throw new DriveHttpError(0, ""); // the page was closed: nothing gets out
    if (!state.online) throw new DriveHttpError(0, "");
    if (roll() < chance) {
      state.faults++;
      throw error();
    }
  };
  const open = (photo: string): Ticket => {
    const url = `s${++next}`;
    sessions.set(url, { photo, bytes: [], spoiled: roll() < 0.05 });
    return { photo_id: photo, drive_upload_url: url, chunk_size: 64, thumb: null, display: null };
  };
  const deps = (): Omit<UploadDeps, "persistence"> => ({
    async tickets(_folder, files) {
      fault(0.1, () => new ApiError(503, "unavailable", "busy"));
      return files.map((f) => {
        if ([...photos.values()].some((p) => p.name === f.name && p.whole)) return "already_there" as const;
        const id = `p${photos.size + 1}`;
        photos.set(id, { name: f.name, completions: 0 });
        return open(id);
      });
    },
    async restart(photo) {
      fault(0.1, () => new ApiError(502, "bad_gateway", "busy"));
      return open(photo);
    },
    async complete(photo, done) {
      fault(0.1, () => new ApiError(503, "unavailable", "busy"));
      const s = [...sessions.values()].find((x) => x.fileId === done.drive_file_id)!;
      if (s.spoiled) {
        s.fileId = undefined;
        throw new ApiError(422, "upload_corrupt", "damaged");
      }
      const p = photos.get(photo)!;
      p.whole = s.bytes;
      p.completions++;
      // the answer itself can be lost after the server did the work
      fault(0.1, () => new ApiError(0, "network_error", "lost answer"));
    },
    abort: async () => undefined,
    async sendChunk(url, file, start, chunk): Promise<DriveReply> {
      fault(0.05, () => new DriveHttpError(429, ""));
      const s = sessions.get(url)!;
      if (start !== s.bytes.length) throw new DriveHttpError(400, "badRange");
      const part = new Uint8Array(await file.arrayBuffer()).subarray(start, start + chunk);
      await pause(1);
      const cut = roll() < 0.35 || !state.online || state.dead;
      s.bytes.push(...part.subarray(0, cut ? Math.floor(part.length * roll()) : part.length));
      if (cut) {
        state.faults++;
        throw new DriveHttpError(0, "");
      }
      if (s.bytes.length < file.size) return { done: false, received: s.bytes.length };
      s.fileId = `file-${url}`;
      fault(0.1, () => new DriveHttpError(0, "")); // it all arrived, but the answer didn't
      return { done: true, fileId: s.fileId };
    },
    async askDrive(url) {
      fault(0.1, () => new DriveHttpError(503, ""));
      const s = sessions.get(url)!;
      return s.fileId ? { done: true, fileId: s.fileId } : { done: false, received: s.bytes.length };
    },
    makeCopies: async () => null,
    putCopy: async () => undefined,
    md5: async () => "0".repeat(32),
    probe: async () => state.online && !state.dead,
    pace: new Pace({ filesPerSecond: 1000 }), // the real three a second only makes the test slow
    probeEveryMs: 5,
    retry: { baseMs: 1, attempts: 3, sleep: () => pause(0) },
    comeBackMs: () => 5,
  });
  return { photos, state, deps };
}

async function until(check: () => boolean) {
  const end = Date.now() + 15_000;
  while (!check()) {
    if (Date.now() > end) throw new Error("timed out");
    await pause(5);
  }
}

describe("sixty photos over a bad network", () => {
  it.each([1, 2, 3, 4, 5, 6, 7, 8])(
    "every photo arrives whole and once, through drops, outages and a reload (run %i)",
    async (seed) => {
      const files = Array.from(
        { length: 60 },
        (_, n) => new File([contents(n)], `IMG_${n}.jpg`, { type: "image/jpeg", lastModified: 1 }),
      );
      const line = badLine(seed);
      const persistence = new MemoryPersistence();
      const firstLine = line.deps();
      const first = new UploadManager({ ...firstLine, persistence });
      await first.start("me");
      first.add("folder", "order", withoutSource(files));
      const arrived = () => [...line.photos.values()].filter((p) => p.whole).length;

      await until(() => arrived() >= 15);
      line.state.online = false; // the internet goes for a while
      await pause(40);
      line.state.online = true;
      await until(() => arrived() >= 30);

      // the page closes mid-upload: what it had saved is all the next one knows
      const saved = new MemoryPersistence();
      for (const item of await persistence.all("me")) await saved.put(item);
      line.state.dead = true;
      await pause(20);
      line.state.dead = false;
      for (const key of Object.keys(firstLine) as (keyof typeof firstLine)[])
        if (typeof firstLine[key] === "function")
          Object.assign(first["deps"], { [key]: () => new Promise(() => undefined) });

      const second = new UploadManager({ ...line.deps(), persistence: saved });
      await second.start("me");
      second.add("folder", "order", withoutSource(files)); // the same folder, chosen again
      await until(() => second.getSnapshot().every((u) => u.state === "done"));

      const whole = [...line.photos.values()].filter((p) => p.whole);
      expect(line.state.faults).toBeGreaterThan(50);
      expect(whole.map((p) => p.name).sort()).toEqual(files.map((f) => f.name).sort()); // all, once each
      for (const p of whole) expect(p.whole).toEqual([...contents(Number(/\d+/.exec(p.name)![0]))]); // byte for byte
    },
    40_000,
  );
});
