const rawExtension = /\.(cr2|cr3|nef|nrw|arw|raf|dng|rw2|orf|pef|srw|3fr|iiq)$/i;

function stem(path: string) {
  return path
    .split(/[\\/]/)
    .pop()!
    .replace(/\.[^.]+$/, "")
    .normalize("NFC")
    .toLowerCase();
}

export function matchOriginals(names: string[], paths: string[]) {
  const index = new Map<string, string[]>();
  for (const path of paths) {
    if (!rawExtension.test(path)) continue;
    const key = stem(path);
    const group = index.get(key);
    if (group) group.push(path);
    else index.set(key, [path]);
  }
  return names.map((filename) => ({ filename, candidates: index.get(stem(filename)) ?? [] }));
}
