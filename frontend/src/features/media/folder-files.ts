/** Photo files the studio uploads: web formats plus common camera RAW formats. */
export const PHOTO_ACCEPT = "image/jpeg,image/png,image/webp,.cr2,.cr3,.nef,.arw,.dng,.raf,.orf,.rw2";
const PHOTO_EXT = /\.(jpe?g|png|webp|cr2|cr3|nef|arw|dng|raf|orf|rw2)$/i;

export function isPhotoFile(file: { name: string }): boolean {
  return PHOTO_EXT.test(file.name);
}

/** Splits picked files into photos to upload and how many other files were skipped. */
export function photosOnly(files: Iterable<File>): { photos: File[]; skipped: number } {
  const all = Array.from(files);
  const photos = all
    .filter(isPhotoFile)
    .sort((a, b) => a.name.localeCompare(b.name, "en", { numeric: true }));
  return { photos, skipped: all.length - photos.length };
}

type Entry = FileSystemEntry & {
  isFile: boolean;
  isDirectory: boolean;
};

function readAll(dir: FileSystemDirectoryEntry): Promise<FileSystemEntry[]> {
  const reader = dir.createReader();
  const out: FileSystemEntry[] = [];
  return new Promise((resolve, reject) => {
    const next = () =>
      reader.readEntries((batch) => {
        if (batch.length === 0) return resolve(out);
        out.push(...batch);
        next(); // readEntries returns at most ~100 entries per call
      }, reject);
    next();
  });
}

async function walk(entry: Entry): Promise<File[]> {
  if (entry.isFile) {
    return new Promise((resolve) =>
      (entry as unknown as FileSystemFileEntry).file(
        (f) => resolve([f]),
        () => resolve([]),
      ),
    );
  }
  if (entry.isDirectory) {
    const children = await readAll(entry as unknown as FileSystemDirectoryEntry);
    const nested = await Promise.all(children.map((c) => walk(c as Entry)));
    return nested.flat();
  }
  return [];
}

/** Files from a drop, including everything inside dropped folders (and their sub-folders). */
export async function filesFromDrop(data: DataTransfer): Promise<File[]> {
  const entries = Array.from(data.items)
    .map((i) => i.webkitGetAsEntry?.() as Entry | null)
    .filter((e): e is Entry => Boolean(e));
  if (entries.length === 0) return Array.from(data.files);
  const nested = await Promise.all(entries.map(walk));
  return nested.flat();
}
