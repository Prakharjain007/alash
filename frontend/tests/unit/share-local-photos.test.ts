import { describe, expect, it } from "vitest";

import { readFolder, toggle } from "@/features/shares/local-photos";
import type { Picked } from "@/features/media/uploads/sources";

function picked(path: string): Picked {
  const parts = path.split("/");
  const file = new File(["x"], parts[parts.length - 1]!);
  Object.defineProperty(file, "webkitRelativePath", { value: `Wedding/${path}` });
  return { file, source: null };
}

describe("readFolder", () => {
  it("keeps web photos, pairs RAW with JPEG and counts RAW-only shots", () => {
    const folder = readFolder(
      [
        "Haldi/IMG_2.jpg",
        "Haldi/IMG_2.CR3",
        "Haldi/IMG_10.jpg",
        "IMG_1.NEF",
        "notes.txt",
        "Sangeet/a.png",
      ].map(picked),
    );
    expect(folder.photos.map((p) => p.key)).toEqual(["Haldi/IMG_2.jpg", "Haldi/IMG_10.jpg", "Sangeet/a.png"]);
    expect(folder.folders).toEqual([
      { path: "Haldi", count: 2 },
      { path: "Sangeet", count: 1 },
    ]);
    expect(folder.pairedRaw).toBe(1);
    expect(folder.rawOnly).toEqual(["IMG_1.NEF"]);
    expect(folder.other).toBe(1);
  });
});

describe("toggle", () => {
  const photos = readFolder(["a.jpg", "b.jpg", "c.jpg", "d.jpg"].map(picked)).photos;
  const key = (name: string) => `/${name}`;

  it("ticks and unticks one photo", () => {
    const on = toggle(new Set(), photos, key("b.jpg"), null, false);
    expect([...on]).toEqual([key("b.jpg")]);
    expect(toggle(on, photos, key("b.jpg"), null, false).size).toBe(0);
  });

  it("shift-click ticks the range from the last click", () => {
    const first = toggle(new Set(), photos, key("a.jpg"), null, false);
    const range = toggle(first, photos, key("c.jpg"), key("a.jpg"), true);
    expect([...range].sort()).toEqual([key("a.jpg"), key("b.jpg"), key("c.jpg")]);
  });
});
