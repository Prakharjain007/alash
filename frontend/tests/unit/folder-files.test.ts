import { describe, expect, it } from "vitest";

import { isPhotoFile, photosOnly } from "@/features/media/folder-files";

const file = (name: string) => new File(["x"], name);

describe("folder upload filter", () => {
  it("keeps JPEG, web and RAW photos and skips everything else", () => {
    expect(isPhotoFile(file("IMG_0001.JPG"))).toBe(true);
    expect(isPhotoFile(file("DSC_1001.NEF"))).toBe(true);
    expect(isPhotoFile(file("notes.txt"))).toBe(false);
    expect(isPhotoFile(file(".DS_Store"))).toBe(false);
  });

  it("sorts photos in camera order and counts skipped files", () => {
    const { photos, skipped } = photosOnly([
      file("IMG_10.jpg"),
      file("Thumbs.db"),
      file("IMG_2.jpg"),
      file("IMG_1.cr3"),
    ]);
    expect(photos.map((f) => f.name)).toEqual(["IMG_1.cr3", "IMG_2.jpg", "IMG_10.jpg"]);
    expect(skipped).toBe(1);
  });
});
