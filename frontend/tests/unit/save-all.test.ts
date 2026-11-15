import { describe, expect, it } from "vitest";

import { buildZip, crc32, zipName } from "@/features/guest/save-all";

const u32 = (b: Uint8Array, at: number) => new DataView(b.buffer).getUint32(at, true);
const u16 = (b: Uint8Array, at: number) => new DataView(b.buffer).getUint16(at, true);

describe("save-all ZIP", () => {
  it("computes the standard CRC-32", () => {
    expect(crc32(new TextEncoder().encode("123456789"))).toBe(0xcbf43926);
  });

  it("stores each file with headers, a central directory and the end record", async () => {
    const a = new Uint8Array([1, 2, 3]);
    const b = new Uint8Array([9, 8, 7, 6]);
    const zip = new Uint8Array(
      await buildZip([
        { name: "photo-001.webp", data: a },
        { name: "photo-002.webp", data: b },
      ]).arrayBuffer(),
    );
    expect(u32(zip, 0)).toBe(0x04034b50);
    expect(u32(zip, 18)).toBe(3); // stored size of the first file
    const end = zip.length - 22;
    expect(u32(zip, end)).toBe(0x06054b50);
    expect(u16(zip, end + 10)).toBe(2); // two entries
    const dirOffset = u32(zip, end + 16);
    expect(u32(zip, dirOffset)).toBe(0x02014b50);
    expect(u32(zip, dirOffset + 16)).toBe(crc32(a));
    // the first file's bytes follow its 30-byte header and name
    expect([...zip.slice(30 + 14, 30 + 14 + 3)]).toEqual([1, 2, 3]);
  });

  it("names parts and strips characters phones can't save", () => {
    expect(zipName('Riya / Arjun: "Sangeet"', 1, 1)).toBe("Riya Arjun Sangeet - my photos.zip");
    expect(zipName("Reception", 2, 3)).toBe("Reception - my photos (2 of 3).zip");
  });
});
