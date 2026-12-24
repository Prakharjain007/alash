import { beforeEach, describe, expect, it, vi } from "vitest";

const fake = vi.hoisted(() => ({
  POST: vi.fn(),
  DELETE: vi.fn(),
  put: vi.fn(),
  ask: vi.fn(),
  copies: vi.fn(),
}));
vi.mock("@/lib/api/client", () => ({ api: { POST: fake.POST, DELETE: fake.DELETE } }));
vi.mock("@/lib/api/errors", async (original) => ({
  ...(await original<typeof import("@/lib/api/errors")>()),
  call: (work: Promise<unknown>) => work,
}));
vi.mock("@/features/media/uploads/drive-upload", async (original) => ({
  ...(await original<typeof import("@/features/media/uploads/drive-upload")>()),
  putDriveChunk: fake.put,
  askDrive: fake.ask,
}));
vi.mock("@/features/media/uploads/file-work", () => ({ webCopies: fake.copies, md5: vi.fn() }));

import { DriveHttpError } from "@/features/media/uploads/drive-upload";
import { UploadManager } from "@/features/media/uploads/manager";
import { MemoryPersistence } from "@/features/media/uploads/persist";
import { withoutSource } from "@/features/media/uploads/sources";
import { shareDeps } from "@/features/shares/share-uploads";
import { ApiError } from "@/lib/api/errors";

const file = (name: string, type: string, size = 10) =>
  new File([new Uint8Array(size)], name, { type, lastModified: 1 });
const quick = { retry: { baseMs: 1, attempts: 2, sleep: async () => undefined }, comeBackMs: () => 5 };
const queue = (persistence = new MemoryPersistence()) =>
  new UploadManager({ ...shareDeps, ...quick, persistence });
const until = (check: () => void) => vi.waitFor(check, { timeout: 4000, interval: 5 });

const UPLOADS = "/api/v1/shares/{share_id}/uploads";
const bodies = (path: string) =>
  fake.POST.mock.calls.filter(([p]) => p === path).map(([, options]) => options.body);
let next = 0;

describe("share uploads on the shared queue", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    next = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(null, { status: 200 })),
    );
    fake.copies.mockResolvedValue({ thumb: new Blob(), display: new Blob(), width: 2048, height: 1365 });
    fake.DELETE.mockResolvedValue(undefined);
    fake.put.mockImplementation(async (url: string) => ({ done: true, fileId: `drive-${url}` }));
    fake.POST.mockImplementation(async (path: string, { body }) => {
      if (path !== UPLOADS) return {};
      const tickets = body.files
        .filter((f: { filename: string }) => !f.filename.startsWith("have") && !f.filename.startsWith("big"))
        .map((f: { filename: string; content_type: string }) => {
          const id = `p${++next}`;
          const signed = f.content_type.startsWith("image/") ? { url: `copy-${id}`, headers: {} } : null;
          return {
            photo_id: id,
            filename: f.filename,
            drive_upload_url: `s-${id}`,
            thumb: signed,
            display: signed,
          };
        });
      const named = (start: string) =>
        body.files.map((f: { filename: string }) => f.filename).filter((n: string) => n.startsWith(start));
      return {
        tickets,
        already_there: named("have"),
        rejected: named("big").map((n: string) => `${n}: larger than 5 GB`),
      };
    });
  });

  it("sends photos with their web copies, other files without, and matches each answer to its file", async () => {
    const q = queue();
    await q.start("me");
    q.add(
      "share",
      "share",
      withoutSource([
        file("a.jpg", "image/jpeg"),
        file("have.jpg", "image/jpeg"),
        file("big.mov", "video/quicktime"),
        file("clip.mp4", "video/mp4"),
      ]),
    );
    await until(() =>
      expect(q.getSnapshot().map((u) => u.state)).toEqual(["done", "done", "failed", "done"]),
    );
    expect(q.getSnapshot()[2]?.error).toBe("big.mov: larger than 5 GB");
    const done = bodies("/api/v1/shares/{share_id}/photos/{photo_id}/complete");
    expect(done).toContainEqual({ drive_file_id: "drive-s-p1", width: 2048, height: 1365 });
    expect(done).toContainEqual({ drive_file_id: "drive-s-p2" });
    expect(fake.copies).toHaveBeenCalledTimes(1);
  });

  it("carries on after a reload with the same upload, from where Google stands", async () => {
    const persistence = new MemoryPersistence();
    fake.put.mockImplementation(() => new Promise(() => undefined)); // the tab closes mid-file
    const first = queue(persistence);
    await first.start("me");
    first.add("share", "share", withoutSource([file("a.jpg", "image/jpeg")]));
    await until(() => expect(fake.put).toHaveBeenCalled());
    const saved = new MemoryPersistence();
    for (const item of await persistence.all("me")) await saved.put(item);

    fake.ask.mockResolvedValue({ done: false, received: 6 });
    fake.put.mockClear();
    fake.put.mockImplementation(async (url: string) => ({ done: true, fileId: `drive-${url}` }));
    const second = queue(saved);
    await second.start("me");
    expect(second.getSnapshot()[0]?.state).toBe("needs_file");
    second.supply(withoutSource([file("a.jpg", "image/jpeg")]));
    await until(() => expect(second.getSnapshot()[0]?.state).toBe("done"));
    expect(fake.put.mock.calls[0]?.slice(0, 1)).toEqual(["s-p1"]);
    expect(fake.put.mock.calls[0]?.[2]).toBe(6); // only the rest
    expect(bodies(UPLOADS)).toHaveLength(1); // no second item on the share
  });

  it("waits and asks again when Google is slow, and replaces an item whose session ended", async () => {
    let slow = true;
    let gone = true;
    const usual = fake.POST.getMockImplementation()!;
    fake.POST.mockImplementation(async (path: string, options: unknown) => {
      if (path === UPLOADS && slow) {
        slow = false;
        throw new ApiError(409, "drive_unavailable", "Google Drive didn't answer. Try again.");
      }
      return usual(path, options);
    });
    fake.put.mockImplementation(async (url: string) => {
      if (gone) {
        gone = false;
        throw new DriveHttpError(404, "notFound");
      }
      return { done: true, fileId: `drive-${url}` };
    });
    const q = queue();
    await q.start("me");
    q.add("share", "share", withoutSource([file("a.jpg", "image/jpeg")]));
    await until(() => expect(q.getSnapshot()[0]?.state).toBe("done"));
    expect(fake.DELETE).toHaveBeenCalledTimes(1); // the half-made item went
    expect(fake.put.mock.calls.map(([url]) => url)).toEqual(["s-p1", "s-p2"]);
  });
});
