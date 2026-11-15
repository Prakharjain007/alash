/**
 * "Download all" for guests, built on the guest's own phone: the photos they were already shown are
 * fetched (from the CDN cache, like any view) and packed into ZIP files in the browser. Nothing is
 * zipped or stored on our servers, so it costs no more than downloading them one by one.
 *
 * Photos are already compressed (WebP), so the ZIP stores them as they are: fast on low-end phones
 * and no compression library needed. Large sets are split into parts so a phone never holds more than
 * one part in memory.
 */

export const PART_SIZE = 50; // ≈ 25 MB of display copies per ZIP
const CONCURRENCY = 4;

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  return table;
})();

export function crc32(data: Uint8Array): number {
  let crc = 0xffffffff;
  for (let i = 0; i < data.length; i++) crc = CRC_TABLE[(crc ^ data[i]) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

export type ZipEntry = { name: string; data: Uint8Array };

/** A ZIP archive (method 0, "stored") of the given files. */
export function buildZip(entries: ZipEntry[]): Blob {
  const encoder = new TextEncoder();
  const parts: BlobPart[] = [];
  const central: Uint8Array[] = [];
  let offset = 0;
  for (const entry of entries) {
    const name = encoder.encode(entry.name);
    const crc = crc32(entry.data);
    const size = entry.data.length;
    const local = new DataView(new ArrayBuffer(30));
    local.setUint32(0, 0x04034b50, true); // local file header
    local.setUint16(4, 20, true); // version needed
    local.setUint16(6, 0x0800, true); // UTF-8 names
    local.setUint32(14, crc, true);
    local.setUint32(18, size, true);
    local.setUint32(22, size, true);
    local.setUint16(26, name.length, true);
    parts.push(local.buffer, name, entry.data as Uint8Array<ArrayBuffer>);

    const dir = new DataView(new ArrayBuffer(46));
    dir.setUint32(0, 0x02014b50, true); // central directory header
    dir.setUint16(4, 20, true);
    dir.setUint16(6, 20, true);
    dir.setUint16(8, 0x0800, true);
    dir.setUint32(16, crc, true);
    dir.setUint32(20, size, true);
    dir.setUint32(24, size, true);
    dir.setUint16(28, name.length, true);
    dir.setUint32(42, offset, true);
    const record = new Uint8Array(46 + name.length);
    record.set(new Uint8Array(dir.buffer), 0);
    record.set(name, 46);
    central.push(record);
    offset += 30 + name.length + size;
  }
  const dirSize = central.reduce((n, r) => n + r.length, 0);
  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true); // end of central directory
  end.setUint16(8, entries.length, true);
  end.setUint16(10, entries.length, true);
  end.setUint32(12, dirSize, true);
  end.setUint32(16, offset, true);
  return new Blob([...parts, ...(central as Uint8Array<ArrayBuffer>[]), end.buffer], {
    type: "application/zip",
  });
}

/** Unique, safe file names: photo-001.webp, photo-002.webp, ... */
function fileName(index: number): string {
  return `photo-${String(index + 1).padStart(3, "0")}.webp`;
}

function saveBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export function zipName(title: string, part: number, parts: number): string {
  const base =
    title
      .replace(/[\\/:*?"<>|]+/g, " ")
      .replace(/\s+/g, " ")
      .trim() || "Photos";
  return parts > 1 ? `${base} - my photos (${part} of ${parts}).zip` : `${base} - my photos.zip`;
}

/**
 * Fetches the photos and saves them as one ZIP per part. `onProgress(done, total)` reports each
 * photo fetched. Throws if a photo can't be fetched, so the guest can try again.
 */
export async function saveAll(
  urls: string[],
  title: string,
  onProgress: (done: number, total: number) => void,
): Promise<void> {
  const parts = Math.ceil(urls.length / PART_SIZE);
  let done = 0;
  for (let part = 0; part < parts; part++) {
    const slice = urls.slice(part * PART_SIZE, (part + 1) * PART_SIZE);
    const entries: ZipEntry[] = new Array(slice.length);
    let next = 0;
    const worker = async () => {
      while (next < slice.length) {
        const i = next++;
        const res = await fetch(slice[i], { credentials: "same-origin" });
        if (!res.ok) throw new Error(`photo ${part * PART_SIZE + i + 1}: ${res.status}`);
        entries[i] = { name: fileName(part * PART_SIZE + i), data: new Uint8Array(await res.arrayBuffer()) };
        onProgress(++done, urls.length);
      }
    };
    await Promise.all(Array.from({ length: Math.min(CONCURRENCY, slice.length) }, worker));
    saveBlob(buildZip(entries), zipName(title, part + 1, parts));
  }
}
